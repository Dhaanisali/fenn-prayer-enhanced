"""Prayer Companion for Fenn 0.6.3: entry point, state and navigation.

Threading model: the official helper runs one main loop. Network calls run on
short-lived worker threads that never touch state; they post their result back
into the loop as a {"type": "bg"} message, so every state change and every
draw happens on the main thread. All control events go through one router
(`on_event`), registered once, so redraws never add handlers.
"""

import json
import sys
import threading
import time
from datetime import datetime, timedelta, timezone

import os

# Import sibling modules even under an embedded/isolated Python that does not
# put the script's folder on sys.path.
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdin.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

import fenn
import api
import times
import layout
import dashboard
import taskbar
import settings as settings_view
import locations as locations_view
from storage import REMIND_OPTIONS, Store, clean_place, same_place

IP_REFRESH = 6 * 3600      # re-check approximate location
RETRY_AFTER = 5 * 60       # back-off after a failed request
ALERT_WINDOW = 20 * 60     # "it's time for ..." stays on the dashboard
VIEWS = ("home", "location", "settings")


PLUGIN_FILES = ("main.py", "layout.py", "dashboard.py", "settings.py", "locations.py", "taskbar.py",
                "times.py", "api.py", "storage.py", "fenn.py", "plugin.toml")


def files_stamp():
    """The newest modification time of the plugin's own files."""
    stamp = 0.0
    for name in PLUGIN_FILES:
        try:
            stamp = max(stamp, os.path.getmtime(os.path.join(_HERE, name)))
        except OSError:
            pass
    return stamp


def device_offset():
    """This PC's current UTC offset in seconds."""
    lt = time.localtime()
    return lt.tm_gmtoff if lt.tm_gmtoff is not None else -time.timezone


def zone_offset(tz_name, utc_now):
    """Offset from the IANA database when Python has one (Fenn's usually doesn't)."""
    if not tz_name:
        return None
    try:
        from zoneinfo import ZoneInfo
        off = utc_now.astimezone(ZoneInfo(tz_name)).utcoffset()
        return int(off.total_seconds()) if off is not None else None
    except Exception:
        return None


class Controller:
    def __init__(self, app):
        self.app = app
        self._stamp = files_stamp()
        self._stamp_checked = time.monotonic()
        self.store = Store(app)
        self.view = "home"
        self.sub = None                  # "method" | "adjust" inside settings
        self.dropdown = None             # the open dropdown in settings: "clock" | "names"
        self.page_width = 560
        self.sent = {}                   # surface -> last JSON sent (skip repeats)
        self.inflight = set()
        self.last_try = {}               # request kind -> monotonic time of last attempt
        self.errors = {}                 # request kind -> message for the user
        self.notice = None               # transient (title, detail) shown on the dashboard
        self.notice_until = 0.0
        self.search = {"query": "", "status": None, "results": None, "error": "", "token": 0}
        self.fired = set()               # alert keys already delivered
        self.alert = None                # {"name", "until"} while an at-time alert is shown
        self.pulse_until = 0.0
        self._minute = None
        self._memo = {}
        self.utcnow = lambda: datetime.now(timezone.utc)   # replaceable in tests
        self.device_offset = device_offset
        self.surfaces = {"taskbar": False, "popup": False, "preview": False}   # Fenn's taskbar state
        self.refresh_clock()

    # Time and place ---------------------------------------------------------------

    def place(self):
        s = self.store.settings
        if s["auto"]:
            return s["auto_place"] or s["place"]
        return s["place"] or s["auto_place"]

    def place_mode(self):
        """'auto' (approximate), 'manual', 'fallback' (auto wanted but only a saved city) or None."""
        s = self.store.settings
        p = self.place()
        if not p:
            return None
        if s["auto"]:
            return "auto" if same_place(p, s["auto_place"]) else "fallback"
        return "manual" if same_place(p, s["place"]) else "fallback"

    def offset_info(self):
        """(seconds, source) for the active place: device | zone | api | guess."""
        p = self.place()
        utc = self.utcnow()
        if not p:
            return self.device_offset(), "device"
        if self.store.settings["auto"] and same_place(p, self.store.settings["auto_place"]):
            return self.device_offset(), "device"   # automatic location is where this PC is
        off = zone_offset(p.get("tz"), utc)
        if off is not None:
            return off, "zone"
        if "offset" in p:
            return p["offset"], "api"
        return self.device_offset(), "guess"

    def refresh_clock(self):
        self.offset, self.offset_source = self.offset_info()
        self.now = (self.utcnow() + timedelta(seconds=self.offset)).replace(tzinfo=None)
        self.today = self.now.date()

    def times_for(self, day):
        p = self.place()
        if not p:
            return {}
        s = self.store.settings
        key = (day, p["lat"], p["lon"], self.offset, s["method"], s["school"], tuple(sorted(s["adjust"].items())))
        if key not in self._memo:
            if len(self._memo) > 12:
                self._memo.clear()
            self._memo[key] = times.calculate(day, p["lat"], p["lon"], self.offset / 3600.0,
                                              s["method"], s["school"], s["adjust"])
        return self._memo[key]

    def model(self):
        """Everything the dashboard and tile need for this moment."""
        today = self.times_for(self.today)
        if not today:
            return None
        tomorrow = self.times_for(self.today + timedelta(days=1))
        yesterday = self.times_for(self.today - timedelta(days=1))
        nxt = times.next_prayer(self.now, today, tomorrow, yesterday)
        return {
            "today": today,
            "next": nxt,
            "current": times.current_prayer(self.now, today),
            "progress": times.progress(self.now, nxt),
        }

    def hijri_text(self):
        s = self.store.settings
        day = self.today + timedelta(days=s["hijri_adjust"])
        cached = (self.store.cache.get("hijri") or {}).get(day.isoformat())
        ymd = tuple(cached) if isinstance(cached, list) and len(cached) == 3 else times.hijri_tabular(day)
        return times.hijri_text(ymd, "en")   # digits inside an Arabic text node render reversed

    def name(self, prayer, day=None):
        """Prayer name for a text node of its own (Arabic when chosen)."""
        return times.display_name(prayer, self.store.settings["names"], day or self.today)

    def inline_name(self, prayer, day=None):
        """Prayer name inside a sentence or next to a time: always Latin script.

        Seen on screen: Fenn 0.6.3 lays out a text node containing Arabic right
        to left as a whole, which reverses any Latin words and digits in it
        ("5:54 PM" shows as "MP 45:5"). Arabic only ever goes in its own node.
        """
        return times.display_name(prayer, "en", day or self.today)

    def clock(self, dt):
        return times.clock(dt, self.store.settings["clock24"])

    # Background work --------------------------------------------------------------

    def run_bg(self, kind, fn, *args, token=None, force=False):
        """Runs fn(*args) on a worker; the result comes back as a "bg" message."""
        if kind in self.inflight and kind != "search":
            return
        if not force and time.monotonic() - self.last_try.get(kind, -1e9) < RETRY_AFTER and kind in self.errors:
            return
        self.inflight.add(kind)
        self.last_try[kind] = time.monotonic()
        inbox = self.app._inbox

        def work():
            try:
                msg = {"type": "bg", "kind": kind, "token": token, "ok": True, "value": fn(*args)}
            except api.ApiError as exc:
                msg = {"type": "bg", "kind": kind, "token": token, "ok": False, "error": str(exc)}
            except Exception as exc:  # never let a worker die silently
                msg = {"type": "bg", "kind": kind, "token": token, "ok": False,
                       "error": f"Unexpected error: {type(exc).__name__}"}
            inbox.put(msg)

        threading.Thread(target=work, daemon=True).start()

    def on_bg(self, msg):
        kind, ok = msg.get("kind"), msg.get("ok")
        self.inflight.discard(kind)
        s = self.store.settings
        if ok:
            self.errors.pop(kind, None)
        else:
            self.errors[kind] = msg.get("error") or "Request failed."
            self.app.log(f"{kind}: {self.errors[kind]}", "warning")

        if kind == "ip":
            if ok:
                place = clean_place(msg["value"])
                if place:
                    s["auto_place"] = place
                    self.store.save_settings()
                    self.store.cache["ip_at"] = time.time()
                    self.store.save_cache()
        elif kind == "offset":
            lat, lon = msg["token"]
            if ok:
                stamp = self.today.isoformat()
                for p in [s.get("place"), s.get("auto_place")] + s["places"]:
                    if p and abs(p["lat"] - lat) < 0.01 and abs(p["lon"] - lon) < 0.01:
                        p["offset"], p["offset_day"] = msg["value"], stamp
                self.store.save_settings()
        elif kind == "hijri":
            if ok:
                day = msg["token"]
                h = self.store.cache.setdefault("hijri", {})
                h[day] = list(msg["value"])
                for k in sorted(h)[:-10]:  # keep the cache small
                    h.pop(k, None)
                self.store.save_cache()
        elif kind == "search":
            if msg.get("token") != self.search["token"]:
                return  # an older search finished after a newer one started: ignore it
            if ok:
                self.search.update(status="done", results=msg["value"], error="")
            else:
                self.search.update(status="error", results=None, error=self.errors.get("search", ""))
        self.refresh_clock()
        self.draw()

    def maintain(self, force=False):
        """Starts only the requests that are actually due."""
        s = self.store.settings
        if s["auto"]:
            due = time.time() - float(self.store.cache.get("ip_at") or 0) > IP_REFRESH
            if due or not s["auto_place"] or force:
                self.run_bg("ip", api.place_from_ip, force=force)
        p = self.place()
        if p and self.offset_source in ("guess", "api") and p.get("offset_day") != self.today.isoformat():
            self.run_bg("offset", api.utc_offset, p["lat"], p["lon"], token=(p["lat"], p["lon"]), force=force)
        hday = (self.today + timedelta(days=s["hijri_adjust"])).isoformat()
        if hday not in (self.store.cache.get("hijri") or {}):
            self.run_bg("hijri", api.hijri, self.today + timedelta(days=s["hijri_adjust"]), token=hday)

    # Alerts -----------------------------------------------------------------------

    def check_alerts(self, m):
        s = self.store.settings
        if not m or not m["next"] or not s["alerts"]:
            return
        nxt = m["next"]
        day_key = nxt["dt"].date().isoformat()
        secs = (nxt["dt"] - self.now).total_seconds()
        name = self.inline_name(nxt["name"], nxt["dt"].date())
        if s["remind"] and 0 < secs <= s["remind"] * 60 and secs > s["remind"] * 60 - 300:
            key = (day_key, nxt["name"], "before", s["remind"])
            if key not in self.fired:
                self.fired.add(key)
                self.pulse_until = time.monotonic() + 60
                self.flash((f"{name} in {s['remind']} minutes", f"Starts at {self.clock(nxt['dt'])}."))
        # At-time alerts look at the prayer that has just begun.
        cur = m["current"]
        if s["at_time"] and cur:
            start = m["today"][cur]
            since = (self.now - start).total_seconds()
            key = (self.today.isoformat(), cur, "at")
            if 0 <= since < 300 and key not in self.fired:
                self.fired.add(key)
                self.pulse_until = time.monotonic() + 90
                self.alert = {"name": cur, "until": time.monotonic() + ALERT_WINDOW}
                if s["open_on_alert"]:
                    self.app.show()
        if len(self.fired) > 64:
            self.fired = {k for k in self.fired if k[0] >= (self.today - timedelta(days=1)).isoformat()}

    def flash(self, notice, seconds=60):
        self.notice = notice
        self.notice_until = time.monotonic() + seconds

    # Drawing ----------------------------------------------------------------------

    def send(self, surface, message):
        raw = json.dumps(message, sort_keys=True, ensure_ascii=False)
        if self.sent.get(surface) != raw:
            self.sent[surface] = raw
            fenn.emit(message)

    def draw_taskbar(self, m):
        """Fenn's taskbar item, plus its preview and popup (each sent once at start
        so Fenn knows hover and click open them, then only while visible)."""
        if not self.store.settings["taskbar"]:
            self.send("bar", {"type": "bar", "segments": []})   # nothing to show: off the bar
            return
        self.send("bar", taskbar.bar(self, m))
        if self.surfaces["preview"] or "preview" not in self.sent:
            self.send("preview", {"type": "preview", "view": taskbar.preview(self, m)})
        if self.surfaces["popup"] or "popup" not in self.sent:
            view, title = taskbar.popup(self, m)
            self.send("popup", {"type": "popup", "view": view, "title": title})

    def on_surface(self, msg):
        t = str(msg.get("type") or "")
        if t == "taskbar":
            self.surfaces["taskbar"] = bool(msg.get("on"))
        elif t.startswith(("popup_", "preview_")):
            kind, _, state = t.partition("_")
            self.surfaces[kind] = state == "open"
        self.refresh_clock()
        self.draw()

    def page_view(self, m):
        if self.view == "location":
            return locations_view.view(self)
        if self.view == "settings":
            return settings_view.view(self)
        return dashboard.view(self, m)

    def draw(self):
        layout.configure(getattr(self.app, "accent", None))
        try:
            if self.notice and time.monotonic() > self.notice_until:
                self.notice = None
            if self.alert and time.monotonic() > self.alert["until"]:
                self.alert = None
            m = self.model()
            self.send("tile", {"type": "tile", "view": dashboard.tile(self, m)})
            s = self.store.settings
            if s["notch_pulse"] and time.monotonic() < self.pulse_until:
                badge = {"kind": "pulse"}
            elif s["notch"] and m and m["next"]:
                badge = {"kind": "ring", "progress": round(m["progress"], 3),
                         "label": self.name(m["next"]["name"], m["next"]["dt"].date())}
            else:
                badge = None
            self.send("badge", {"type": "badge", "badge": badge})
            self.send("active", {"type": "active", "active": bool(self.alert)})
            self.draw_taskbar(m)
            if self.app.page_open or "page" not in self.sent:
                self.send("page", {"type": "page", "view": self.page_view(m), "actions": layout.PAGE_ACTIONS})
        except Exception as exc:
            import traceback
            traceback.print_exc()
            self.app.log(f"draw failed: {type(exc).__name__}: {exc}", "error")

    def files_changed(self):
        """True when the plugin's files were replaced (an update was copied in)."""
        now = time.monotonic()
        if now - self._stamp_checked < 3:
            return False
        self._stamp_checked = now
        return files_stamp() > self._stamp

    def tick(self):
        """Once a second: keep the clock, date, alerts and countdown current."""
        if self.files_changed():
            # Fenn starts a plugin again about 2 s after it exits, now with the new files.
            self.app.log("Prayer Companion: files updated, restarting to load them")
            self.app.stop()
            return
        old_day = self.today
        self.refresh_clock()
        minute = (self.today, self.now.hour, self.now.minute)
        m = self.model()
        self.check_alerts(m)
        if self.today != old_day:
            self.maintain()
        if minute != self._minute:
            self._minute = minute
            if self.now.second < 2 or self.today != old_day:
                self.maintain()
            self.draw()
        elif self.store.settings["seconds"] and ((self.app.page_open and self.view == "home")
                                                 or self.surfaces["popup"]):
            self.draw()
        elif time.monotonic() < self.pulse_until + 2:
            self.draw()

    # Events -----------------------------------------------------------------------

    def navigate(self, view):
        if view in VIEWS:
            self.view = view
            self.sub = None
            self.dropdown = None

    def set_place(self, place):
        place = clean_place(place)
        if not place:
            return
        s = self.store.settings
        old = next((p for p in s["places"] if same_place(p, place)), None)
        if old and "offset" in old and "offset" not in place:
            place["offset"], place["offset_day"] = old["offset"], old["offset_day"]
        s["auto"] = False
        s["place"] = place
        self.store.remember_place(place)
        self.store.save_settings()
        self._memo.clear()
        self.refresh_clock()
        self.maintain()

    def on_event(self, msg):
        eid = str(msg.get("id") or "")
        value = msg.get("value")
        s = self.store.settings
        changed_calc = False

        if eid.startswith("nav:"):
            self.navigate(eid[4:])
        elif eid == "alert:dismiss":
            self.alert = None
        # Location
        elif eid == "loc:search":
            query = str(value or "").strip()
            self.search["query"] = query
            self.search["token"] += 1
            if len(query) < 2:
                self.search.update(status="short", results=None)
            else:
                self.search.update(status="busy", results=None, error="")
                self.run_bg("search", api.search_places, query, token=self.search["token"], force=True)
        elif eid == "loc:clear":
            self.search.update(query="", status=None, results=None, error="")
            self.search["token"] += 1
        elif eid.startswith("res:"):
            results = self.search.get("results") or []
            i = int(eid[4:]) if eid[4:].isdigit() else -1
            if 0 <= i < len(results):
                self.set_place(results[i])
                self.search.update(query="", status=None, results=None)
                self.flash((f"Location set to {results[i]['name']}", "Prayer times updated."), 6)
                self.view = "home"
        elif eid.startswith("saved:"):
            i = int(eid[6:]) if eid[6:].isdigit() else -1
            if 0 <= i < len(s["places"]):
                self.set_place(dict(s["places"][i]))
        elif eid.startswith("forget:"):
            i = int(eid[7:]) if eid[7:].isdigit() else -1
            self.store.forget_place(i)
            self.store.save_settings()
            self._memo.clear()
        elif eid in ("loc:auto", "set:auto"):
            s["auto"] = bool(value)
            if not s["auto"] and not s["place"] and s["auto_place"]:
                s["place"] = dict(s["auto_place"])      # keep the detected city as the manual one
                self.store.remember_place(s["place"])
            self.store.save_settings()
            changed_calc = True
            if s["auto"]:
                self.errors.pop("ip", None)
                self.run_bg("ip", api.place_from_ip, force=True)
        elif eid == "loc:detect":
            self.errors.pop("ip", None)
            self.run_bg("ip", api.place_from_ip, force=True)
        # Settings
        elif eid.startswith("dd:"):
            self.dropdown = None if self.dropdown == eid[3:] else eid[3:]
        elif eid.startswith("pick:"):
            _, key, idx = (eid.split(":") + ["", ""])[:3]
            if key == "clock" and idx in ("0", "1"):
                s["clock24"] = idx == "1"
            elif key == "names" and idx in ("0", "1"):
                s["names"] = "ar" if idx == "1" else "en"
            elif key == "school" and idx in ("0", "1"):
                s["school"] = int(idx)
                changed_calc = True
            elif key == "remind" and idx.isdigit() and int(idx) < len(REMIND_OPTIONS):
                s["remind"] = REMIND_OPTIONS[int(idx)]
            self.dropdown = None
        elif eid == "set:clock":
            s["clock24"] = _index(value) == 1
        elif eid == "set:names":
            s["names"] = "ar" if _index(value) == 1 else "en"
        elif eid == "set:school":
            s["school"] = 1 if _index(value) == 1 else 0
            changed_calc = True
        elif eid == "set:remind":
            i = _index(value)
            s["remind"] = REMIND_OPTIONS[i] if 0 <= i < len(REMIND_OPTIONS) else s["remind"]
        elif eid in ("set:alerts", "set:at_time", "set:open_on_alert", "set:seconds", "set:show_sunrise",
                     "set:taskbar", "set:notch", "set:notch_pulse"):
            s[eid[4:]] = bool(value)
        elif eid == "set:method":
            self.sub = "method"
        elif eid == "set:adjust":
            self.sub = "adjust"
        elif eid == "sub:back":
            self.sub = None
        elif eid.startswith("method:"):
            try:
                mid = int(eid[7:])
            except ValueError:
                mid = None
            if mid in times.METHODS:
                s["method"] = mid
                changed_calc = True
                self.sub = None
        elif eid.startswith("adj:"):
            _, prayer, op = (eid.split(":") + ["", ""])[:3]
            if prayer in s["adjust"]:
                s["adjust"][prayer] = max(-30, min(30, s["adjust"][prayer] + (1 if op == "plus" else -1)))
                changed_calc = True
            elif prayer == "hijri":
                s["hijri_adjust"] = max(-2, min(2, s["hijri_adjust"] + (1 if op == "plus" else -1)))
                self.maintain()
            elif prayer == "reset":
                s["adjust"] = {k: 0 for k in s["adjust"]}
                s["hijri_adjust"] = 0
                changed_calc = True
        # Taskbar menu and popup
        elif eid in ("bar:open", "bar:location", "bar:settings"):
            self.navigate({"bar:open": "home", "bar:location": "location", "bar:settings": "settings"}[eid])
            fenn.emit({"type": "close_popup"})
            self.app.show()
        elif eid == "bar:hide":
            s["taskbar"] = False
            self.store.save_settings()
        elif eid == "data:open":
            self.app.open(self.store.data_dir)
        elif eid == "notice:close":
            self.notice = None
        elif eid == "retry":
            self.errors.clear()
            self.maintain(force=True)
        else:
            return  # unknown id: nothing to redraw

        if eid.startswith(("set:", "pick:", "method:", "adj:", "loc:auto")):
            self.store.save_settings()
        if changed_calc:
            self._memo.clear()
            self.refresh_clock()
            self.maintain()
        self.draw()

    def on_layout(self, msg):
        if msg.get("target") == "page" and isinstance(msg.get("width"), (int, float)) and msg["width"] > 200:
            self.page_width = int(msg["width"])
        self.draw()


def _index(value):
    if isinstance(value, dict):
        try:
            return int(value.get("index", -1))
        except (TypeError, ValueError):
            return -1
    return -1


def main():
    app = fenn.Plugin()
    c = Controller(app)
    app.on_message("event")(c.on_event)
    app.on_message("bg")(c.on_bg)
    app.on_message("layout")(c.on_layout)
    for t in ("taskbar", "popup_open", "popup_close", "preview_open", "preview_close"):
        app.on_message(t)(c.on_surface)

    @app.on_message("hello")
    def _hello(m):
        c.surfaces["taskbar"] = bool(m.get("taskbar", False))
    for t in ("hello", "theme"):
        app.on_message(t)(lambda m: c.draw())

    @app.on_message("page_open")
    def _opened(_m):
        c.sent.pop("page", None)   # always resend on open so the page is current
        c.refresh_clock()
        c.draw()

    app.every(1, c.tick)
    c.draw()
    c.maintain()
    app.run()


if __name__ == "__main__":
    main()
