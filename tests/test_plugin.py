"""Prayer Companion tests. Standard library only; run with Fenn's own Python:

    %LOCALAPPDATA%\\fenn\\runtimes\\python\\python.exe -m unittest discover -s tests -v

Covers: the manifest against Fenn 0.6.3's accepted keys, every module compiling,
prayer-time accuracy, every screen in many states against Fenn's view schema
and layout rules, navigation, prayer states, persistence across restarts,
location search (including stale results), settings, offline behaviour,
invalid data, old prayer records left untouched, midnight and time zones,
reminders, and a real run of main.py over Fenn's stdin/stdout protocol.
"""

import io
import json
import os
import py_compile
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import date, datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import fenn  # noqa: E402

# Fenn 0.6.3's plugin.toml keys (from Fenn's own error message for unknown keys).
MANIFEST_KEYS = {"id", "name", "icon", "size", "run", "mode", "interval", "hotkey", "accepts_files",
                 "page_size", "requires", "description", "author", "version", "taskbar"}
JUSTIFY = {"start", "center", "end"}          # Fenn rejects anything else ("top" etc.)
ALIGN = {"start", "center", "end"}
TEXT_SIZES = {"small", "body", "title", "big", "huge"}
COLOURS = {"text", "dim", "faint", "accent", "on_accent", "red", "orange", "yellow", "green", "teal",
           "blue", "purple", "pink", "white", "black", "transparent"}
# Icon names used by the plugin, each verified to exist in Fenn 0.6.3's binary.
ICONS = {"moon-stars", "house", "chart-bar", "map-pin", "gear", "fire", "trophy", "check-circle", "check",
         "crosshair", "alarm", "clock", "calendar-blank", "calendar-check", "sun-horizon", "sun", "moon",
         "cloud-sun", "sun-dim", "arrow-clockwise", "warning", "calculator", "sliders-horizontal", "x",
         "plus", "minus", "map-pin-line", "list-checks", "bookmark-simple", "arrow-left", "eye",
         "chart-line", "x-circle", "map-trifold", "list", "chart-pie", "square", "info",
         # 3.3.0: the coloured badges and settings icons (checked in Fenn 0.7.0)
         "timer", "clock-countdown", "bell-simple-ringing", "folder-open", "navigation-arrow", "map-pin-area",
         "caret-up-down", "translate", "hourglass-medium"}
# Fields each node type may carry (from the official helper for this Fenn version).
FIELDS = {
    "column": {"children", "gap", "align", "justify", "scroll", "id"},
    "row": {"children", "gap", "align"},
    "grid": {"columns", "children", "gap"},
    "card": {"children", "padding", "gap"},
    "spacer": {"size"},
    "divider": set(),
    "text": {"text", "size", "color", "bold", "wrap", "mono"},
    "icon": {"icon", "size", "color", "fill"},
    "image": {"path", "base64", "width", "height", "rounding"},
    "progress": {"value", "color", "width"},
    "ring": {"value", "label", "size", "color"},
    "sparkline": {"values", "max", "color", "width", "height"},
    "list": {"items"},
    "canvas": {"height", "width", "id", "keys", "shapes"},
    "button": {"id", "label", "icon", "primary", "width"},
    "toggle": {"id", "value", "label"},
    "slider": {"id", "value", "min", "max", "step", "width"},
    "input": {"id", "value", "hint", "width", "live"},
    "chips": {"id", "options", "selected"},
}
SHAPES = {"rect", "circle", "line", "polygon", "arc", "text", "icon"}
CONTROLS = {"button", "toggle", "slider", "input", "chips"}
FENN_EXE = r"C:\Program Files\WindowsApps\Gegucha.FennFloatingNotchTaskbar_0.6.3.0_x64__0qns2sjqxz5gp\fenn.exe"
# The icon check also runs against the newest installed Fenn (0.7.0 here).
FENN_EXE_NEW = r"C:\Program Files\WindowsApps\Gegucha.FennFloatingNotchTaskbar_0.7.0.0_x64__0qns2sjqxz5gp\fenn.exe"


def colour_ok(v):
    return v in COLOURS or bool(re.fullmatch(r"#[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?", v))


class Checker:
    """Validates one view tree against Fenn 0.6.3's schema and layout rules."""

    def __init__(self, case, where):
        self.case, self.where, self.ids = case, where, []

    def walk(self, node, parent=None):
        c, w = self.case, self.where
        c.assertIsInstance(node, dict, w)
        t = node.get("type")
        c.assertIn(t, FIELDS, f"{w}: unknown node type {t}")
        extra = set(node) - FIELDS[t] - {"type", "tooltip"}
        c.assertFalse(extra, f"{w}: {t} has unsupported fields {extra}")
        if "justify" in node:
            c.assertIn(node["justify"], JUSTIFY, f"{w}: justify {node['justify']}")
        if "align" in node:
            c.assertIn(node["align"], ALIGN, f"{w}: align {node['align']}")
        for key in ("text", "label", "tooltip"):
            value = node.get(key)
            if isinstance(value, str) and re.search(r"[؀-ۿ]", value):
                # Seen on screen: a node with Arabic is laid out right-to-left as a whole,
                # so any Latin letters or digits in it come out reversed.
                c.assertFalse(re.search(r"[A-Za-z0-9]", value), f"{w}: mixed Arabic/Latin text {value!r}")
        if t == "text":
            c.assertIsInstance(node["text"], str, w)
            if "size" in node:
                c.assertIn(node["size"], TEXT_SIZES, w)
        if t in ("icon",) or (t == "button" and "icon" in node):
            c.assertIn(node["icon"], ICONS, f"{w}: icon {node.get('icon')}")
        for key in ("color",):
            if isinstance(node.get(key), str):
                c.assertTrue(colour_ok(node[key]), f"{w}: colour {node[key]}")
        if t in CONTROLS or (t == "canvas" and "id" in node):
            c.assertIsInstance(node.get("id"), str, w)
            self.ids.append(node["id"])
        if t == "list":
            for it in node["items"]:
                self.ids.append(it["id"])
                if "icon" in it:
                    c.assertIn(it["icon"], ICONS, f"{w}: list icon {it['icon']}")
        if t == "chips":
            c.assertTrue(0 <= node["selected"] < len(node["options"]), f"{w}: chips selection")
        if t in ("progress", "ring"):
            c.assertTrue(0.0 <= node["value"] <= 1.0, f"{w}: {t} value {node['value']}")
        if t == "canvas":
            c.assertGreater(node["height"], 0)
            for s in node["shapes"]:
                c.assertIn(s["type"], SHAPES, w)
                for key in ("color", "fill", "stroke"):
                    if isinstance(s.get(key), str):
                        c.assertTrue(colour_ok(s[key]), f"{w}: shape colour {s[key]}")
                if s["type"] == "rect" and "width" in node:
                    c.assertLessEqual(s["x"] + s["w"], node["width"] + 0.5, f"{w}: shape outside canvas")
        if t == "row":
            kids = node["children"]
            if parent is not None and parent.get("type") in ("column", "card"):
                c.assertTrue(any(k["type"] == "spacer" for k in kids),
                             f"{w}: row in a column/card without a spacer stretches to full height")
            if node.get("align") == "center":
                for k in kids:
                    c.assertFalse(k["type"] == "input", f"{w}: input in a centred row")
                    c.assertFalse(k["type"] == "text" and k.get("wrap"), f"{w}: wrapping text in a centred row")
            flex = [i for i, k in enumerate(kids) if k["type"] == "spacer" and "size" not in k]
            if flex:
                # Seen on screen: a nested row after a spacer takes all the remaining width,
                # so the spacer collapses and nothing gets right-aligned.
                after = kids[flex[0] + 1:]
                c.assertFalse(any(k["type"] == "row" for k in after), f"{w}: nested row after a spacer")
        if t == "card" and len(node["children"]) > 1:
            # Seen on screen in Fenn 0.6.3: a row holding a button as a card's second
            # child gets extra height and its button drops below centre.
            second = node["children"][1]
            # Later seen with switches and plain rows too: any row there gets extra height
            # and its words drift above its icon (layout.card groups such rows).
            c.assertFalse(second["type"] == "row", f"{w}: row as a card's second child")
            # Seen on screen in 3.3.2 (Settings > Prayer calculation): when the card is just a
            # heading plus one column, a button row first in that column still drops below
            # centre. (Display, whose column is followed by more rows, renders fine, and so
            # does Settings > Location, whose first row is a switch.)
            if len(node["children"]) == 2:
                first = second
                while first.get("type") == "column" and first.get("children"):
                    first = first["children"][0]
                c.assertFalse(first.get("type") == "row" and any(k["type"] == "button" for k in first["children"]),
                              f"{w}: heading + one column whose first row holds a button")
        if t == "column" and node.get("scroll") and parent is not None:
            c.fail(f"{w}: nested scroll container")
        for child in node.get("children", []):
            self.walk(child, node)

    def finish(self):
        dup = {i for i in self.ids if self.ids.count(i) > 1}
        self.case.assertFalse(dup, f"{self.where}: duplicate ids {dup}")


# Test doubles --------------------------------------------------------------------

class Sent:
    def __init__(self):
        self.messages = []

    def __call__(self, message):
        json.dumps(message)
        self.messages.append(message)

    def last(self, type_):
        for m in reversed(self.messages):
            if m["type"] == type_:
                return m
        return None


MAKKAH = {"name": "Makkah", "region": "Makkah Province", "country": "Saudi Arabia", "cc": "SA",
          "lat": 21.4225, "lon": 39.8262, "tz": "Asia/Riyadh"}
CAIRO = {"name": "Cairo", "region": "Cairo", "country": "Egypt", "cc": "EG",
         "lat": 30.0444, "lon": 31.2357, "tz": "Africa/Cairo"}


class Env:
    """A Controller with a temp data folder, captured output, a fixed clock and fake network."""

    def __init__(self, data_dir=None, utc=None, settings=None, history=None, network=None):
        import api
        import main
        self.api, self.main = api, main
        self.own_dir = data_dir is None
        self.dir = data_dir or tempfile.mkdtemp(prefix="prayer-test-")
        if settings is not None:
            with open(os.path.join(self.dir, "settings.json"), "w", encoding="utf-8") as f:
                json.dump(settings, f)
        if history is not None:
            with open(os.path.join(self.dir, "prayer_log.json"), "w", encoding="utf-8") as f:
                f.write(history if isinstance(history, str) else json.dumps(history))
        os.environ["FENN_DATA_DIR"] = self.dir
        self.sent = Sent()
        self._orig_emit = fenn.emit
        fenn.emit = self.sent
        self.network = network or {}
        self._orig = {n: getattr(api, n) for n in ("place_from_ip", "utc_offset", "hijri", "search_places")}
        for n in self._orig:
            setattr(api, n, self._fake(n))
        self.app = fenn.Plugin()
        self.app.page_open = True
        self.utc = utc or datetime(2026, 12, 2, 12, 15, tzinfo=timezone.utc)   # 15:15 in Makkah
        main.device_offset = lambda: 10800
        self.c = main.Controller(self.app)
        self.c.utcnow = lambda: self.utc
        self.c.device_offset = lambda: 10800
        self.c.refresh_clock()

    def _fake(self, name):
        def call(*args):
            v = self.network.get(name, self.api.ApiError("No internet connection, or the service is unreachable."))
            if isinstance(v, Exception):
                raise v
            return v(*args) if callable(v) else v
        return call

    def pump(self, wait=2.0):
        """Delivers finished background results to the controller (as the main loop would)."""
        end = time.time() + wait
        while self.c.inflight and time.time() < end:
            try:
                msg = self.app._inbox.get(timeout=0.05)
            except queue.Empty:
                continue
            if msg.get("type") == "bg":
                self.c.on_bg(msg)

    def event(self, id_, value=None, kind="click"):
        msg = {"type": "event", "id": id_, "kind": kind}
        if value is not None:
            msg["value"] = value
        self.c.on_event(msg)
        self.pump()

    def page(self):
        return self.sent.last("page")

    def close(self):
        fenn.emit = self._orig_emit
        for n, f in self._orig.items():
            setattr(self.api, n, f)
        if self.own_dir:
            shutil.rmtree(self.dir, ignore_errors=True)


def texts(node):
    out = []
    if isinstance(node, dict):
        if node.get("type") == "text":
            out.append(node["text"])
        if node.get("type") == "button" and node.get("label"):
            out.append(node["label"])
        for it in node.get("items", []):
            out.append(it.get("title", ""))
        for ch in node.get("children", []):
            out += texts(ch)
    return out


def ids(node):
    out = []
    if isinstance(node, dict):
        if "id" in node and node.get("type") != "column":
            out.append(node["id"])
        out += [it["id"] for it in node.get("items", [])]
        for ch in node.get("children", []):
            out += ids(ch)
    return out


MANUAL = {"auto": False, "place": dict(MAKKAH, offset=10800, offset_day="2026-12-02"), "places": [MAKKAH],
          "method": 3, "school": 1}


# Tests ---------------------------------------------------------------------------

class ManifestAndModules(unittest.TestCase):
    def test_manifest(self):
        import tomllib
        with open(os.path.join(ROOT, "plugin.toml"), "rb") as f:
            m = tomllib.load(f)
        self.assertFalse(set(m) - MANIFEST_KEYS, f"keys Fenn 0.6.3 rejects: {set(m) - MANIFEST_KEYS}")
        self.assertEqual(m["id"], "prayer-enhanced")   # settings from the old "prayer" id are carried over
        self.assertEqual(m["run"], ["python", "main.py"])
        self.assertIn(m["size"], {"small", "wide", "large"})
        self.assertIn(m["mode"], {"live", "poll"})
        self.assertEqual(len(m["page_size"]), 2)
        self.assertTrue(all(isinstance(v, int) and 300 <= v <= 800 for v in m["page_size"]))

    def test_modules_compile(self):
        for name in os.listdir(ROOT):
            if name.endswith(".py"):
                py_compile.compile(os.path.join(ROOT, name), doraise=True,
                                   cfile=os.path.join(tempfile.gettempdir(), name + "c"))

    def test_helper_is_official_063(self):
        with open(os.path.join(ROOT, "fenn.py"), "rb") as f:
            ours = f.read()
        if os.path.exists(FENN_EXE):
            with open(FENN_EXE, "rb") as f:
                self.assertIn(ours[:4000], f.read(), "fenn.py differs from the helper embedded in Fenn 0.6.3")

    def test_icons_exist_in_fenn(self):
        exe = next((e for e in (FENN_EXE_NEW, FENN_EXE) if os.path.exists(e)), None)
        if not exe:
            self.skipTest("Fenn not installed here")
        with open(exe, "rb") as f:
            data = f.read()
        for name in ICONS:
            self.assertRegex(data, rb"(?<![a-z0-9-])" + re.escape(name.encode()) + rb"(?![a-z0-9-])", name)


class TimesTests(unittest.TestCase):
    def test_matches_aladhan(self):
        import times
        # Aladhan's answer for Makkah, 2 Dec 2026, MWL, Hanafi.
        got = times.calculate(date(2026, 12, 2), 21.4225, 39.8262, 3, 3, 1)
        self.assertEqual({k: times.clock(v) for k, v in got.items()},
                         {"Fajr": "05:24", "Sunrise": "06:42", "Dhuhr": "12:10", "Asr": "16:02",
                          "Maghrib": "17:38", "Isha": "18:52"})

    def test_adjustments_and_methods(self):
        import times
        base = times.calculate(date(2026, 12, 2), 30.04, 31.24, 2, 5, 0)
        adj = times.calculate(date(2026, 12, 2), 30.04, 31.24, 2, 5, 0, {"Fajr": 3, "Isha": -2})
        self.assertEqual((adj["Fajr"] - base["Fajr"]).seconds, 180)
        self.assertEqual((base["Isha"] - adj["Isha"]).seconds, 120)
        for mid in times.METHODS:
            t = times.calculate(date(2026, 6, 21), 59.9, 10.75, 2, mid, 0)  # Oslo midsummer
            self.assertEqual(set(t), {"Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"}, mid)
            self.assertLess(t["Fajr"], t["Sunrise"])
            self.assertLess(t["Maghrib"], t["Isha"])

    def test_next_prayer_after_isha_is_tomorrow_fajr(self):
        import times
        d = date(2026, 12, 2)
        today = times.calculate(d, 21.4225, 39.8262, 3)
        tomorrow = times.calculate(d + timedelta(days=1), 21.4225, 39.8262, 3)
        nxt = times.next_prayer(datetime(2026, 12, 2, 23, 0), today, tomorrow)
        self.assertEqual((nxt["name"], nxt["dt"].date()), ("Fajr", d + timedelta(days=1)))
        self.assertEqual(nxt["start"], today["Isha"])
        self.assertTrue(0 < times.progress(datetime(2026, 12, 2, 23, 0), nxt) < 1)

    def test_hijri_and_formatting(self):
        import times
        self.assertEqual(times.hijri_tabular(date(2025, 3, 1)), (1446, 9, 1))
        self.assertEqual(times.clock(datetime(2026, 1, 1, 0, 5), False), "12:05 AM")
        self.assertEqual(times.clock(datetime(2026, 1, 1, 13, 5), True), "13:05")
        self.assertEqual(times.countdown(datetime(2026, 1, 1, 1, 2, 3), datetime(2026, 1, 1)), "1h 02m 03s")
        self.assertEqual(times.display_name("Dhuhr", "en", date(2026, 12, 4)), "Jumu'ah")


class ScreenTests(unittest.TestCase):
    """Every screen, in many states, against Fenn's schema and layout rules."""

    def check(self, view, where):
        ch = Checker(self, where)
        ch.walk(view)
        ch.finish()
        # Shared page shell: one top-anchored scrolling root, gutter row, content column.
        self.assertEqual(view["type"], "column", where)
        self.assertTrue(view.get("scroll"), where)
        self.assertEqual(view.get("justify"), "start", where)
        self.assertEqual(len(view["children"]), 1, where)
        gutter = view["children"][0]
        self.assertEqual([k["type"] for k in gutter["children"]], ["column", "spacer"], where)
        body = gutter["children"][0]
        self.assertEqual(body.get("justify"), "start", where)
        self.assertEqual(body["children"][0]["type"], "row", f"{where}: header must be first")
        return view

    def all_screens(self, env, label):
        env.c.draw()
        msgs = []
        for v in ("home", "location", "settings"):
            env.event("nav:" + v)
            page = env.page()
            self.assertEqual(page["actions"], __import__("layout").PAGE_ACTIONS)
            msgs.append(self.check(page["view"], f"{label}/{v}"))
        for sub in ("set:method", "set:adjust"):
            env.event("nav:settings")
            env.event(sub)
            self.check(env.page()["view"], f"{label}/{sub}")
        env.event("nav:home")
        tile = env.sent.last("tile")["view"]
        Checker(self, f"{label}/tile").walk(tile)
        return msgs

    def test_states(self):
        states = {
            "fresh-offline": dict(),
            "manual": dict(settings=MANUAL),
            "manual-arabic-24h": dict(settings=dict(MANUAL, names="ar", clock24=True)),
            "auto": dict(settings={"auto": True, "auto_place": MAKKAH}),
            "no-tz": dict(settings={"auto": False, "place": CAIRO, "places": [CAIRO, MAKKAH]}),
            "night": dict(settings=MANUAL, utc=datetime(2026, 12, 2, 20, 30, tzinfo=timezone.utc)),
            "alerts-off": dict(settings=dict(MANUAL, alerts=False, show_sunrise=False, seconds=False)),
        }
        for label, kw in states.items():
            env = Env(**kw)
            try:
                for size in ("small", "wide", "large"):
                    env.app.tile_size = size
                    env.c.draw()
                    Checker(self, f"{label}/tile-{size}").walk(env.sent.last("tile")["view"])
                self.all_screens(env, label)
                env.app.page_width = 380
                env.c.page_width = 380
                self.all_screens(env, label + "-narrow")
            finally:
                env.close()

    def test_search_results_and_saved_places(self):
        env = Env(settings=MANUAL,
                  network={"search_places": [MAKKAH, CAIRO, dict(CAIRO, name="Cairo, GA", lat=30.87, lon=-84.2)]})
        try:
            env.event("nav:location")
            env.event("loc:search", "cair", kind="submit")
            view = self.check(env.page()["view"], "search-results")
            self.assertIn("Cairo", texts(view))
            self.all_screens(env, "with-results")
        finally:
            env.close()

    def test_no_tracking_controls_remain(self):
        env = Env(settings=MANUAL)
        try:
            for v in ("home", "location", "settings"):
                env.event("nav:" + v)
                found = ids(env.page()["view"])
                self.assertFalse([i for i in found if i.startswith(("done:", "day:", "cal", "nav:progress"))], found)
                words = " ".join(texts(env.page()["view"]))
                for gone in ("Undo", "streak", "Completed", "Progress"):
                    self.assertNotIn(gone, words)
            self.assertNotIn("nav:progress", [a["id"] for a in env.page()["actions"]])
        finally:
            env.close()


class BehaviourTests(unittest.TestCase):
    def test_navigation_and_actions(self):
        env = Env(settings=MANUAL)
        try:
            for v, marker in (("location", "Location"), ("settings", "Settings"), ("home", "Assalamu alaikum")):
                env.event("nav:" + v)
                self.assertIn(marker, texts(env.page()["view"]))
                self.assertEqual(env.page()["view"]["id"], "pg:" + v)   # each view keeps its own scroll
            env.event("nav:settings")
            env.event("set:method")
            self.assertIn("Calculation method", texts(env.page()["view"]))
            env.event("sub:back")
            self.assertIn("Settings", texts(env.page()["view"]))
            env.event("unknown:thing")   # ignored, no crash
            env.event("nav:progress")    # removed view: ignored, stays where it was
            self.assertEqual(env.c.view, "settings")
        finally:
            env.close()

    def test_prayer_states_on_today(self):
        env = Env(settings=MANUAL)   # 15:15 in Makkah: Dhuhr running, Asr (16:02) next
        try:
            env.event("nav:home")
            words = texts(env.page()["view"])
            self.assertIn("Now · until 4:02 PM", words)
            self.assertIn("Up next · in 47m", words)
            self.assertIn("Passed", words)
            self.assertIn("Upcoming", words)
        finally:
            env.close()

    def test_dropdowns_open_pick_and_save(self):
        env = Env(settings=MANUAL)
        try:
            env.event("nav:settings")
            self.assertNotIn("pick:clock:1", ids(env.page()["view"]))
            env.event("dd:clock")                       # opens the list
            page = env.page()
            ScreenTests.check(self, page["view"], "settings/dropdown-open")
            self.assertIn("pick:clock:1", ids(page["view"]))
            env.event("dd:names")                       # opening another closes the first
            self.assertNotIn("pick:clock:1", ids(env.page()["view"]))
            self.assertIn("pick:names:1", ids(env.page()["view"]))
            env.event("pick:names:1")
            self.assertEqual(env.c.store.settings["names"], "ar")
            self.assertNotIn("pick:names:0", ids(env.page()["view"]))   # closed after a pick
            env.event("dd:clock")
            env.event("pick:clock:1")
            self.assertTrue(env.c.store.settings["clock24"])
            with open(os.path.join(env.dir, "settings.json"), encoding="utf-8") as f:
                saved = json.load(f)
            self.assertTrue(saved["clock24"])
            self.assertEqual(saved["names"], "ar")
            env.event("dd:school")
            env.event("pick:school:1")
            self.assertEqual(env.c.store.settings["school"], 1)
            env.event("dd:remind")
            env.event("pick:remind:4")
            self.assertEqual(env.c.store.settings["remind"], 30)
            env.event("dd:clock")
            env.event("nav:home")                       # leaving the page closes it
            env.event("nav:settings")
            self.assertNotIn("pick:clock:0", ids(env.page()["view"]))
        finally:
            env.close()

    def test_persistence_across_restart(self):
        env = Env(settings=MANUAL)
        d = env.dir
        try:
            env.event("set:clock", {"index": 1, "label": "24-hour"})
            env.event("set:names", {"index": 1, "label": "العربية"})
            env.event("set:school", {"index": 0, "label": "Standard"})
            env.event("set:remind", {"index": 4, "label": "30 min"})
            env.event("set:alerts", False, kind="change")
            env.event("method:5")
            env.event("adj:Isha:plus")
            env.event("adj:hijri:minus")
        finally:
            env.own_dir = False
            env.close()
        env2 = Env(data_dir=d)
        try:
            s = env2.c.store.settings
            self.assertEqual((s["clock24"], s["names"], s["school"], s["remind"], s["alerts"], s["method"]),
                             (True, "ar", 0, 30, False, 5))
            self.assertEqual((s["adjust"]["Isha"], s["hijri_adjust"]), (1, -1))
            self.assertEqual(s["place"]["name"], "Makkah")
        finally:
            env2.own_dir = True
            env2.close()

    def test_existing_v2_data_is_preserved(self):
        old_settings = {"place": None, "auto": True, "auto_place": MAKKAH, "places": [], "method": 3,
                        "school": 1, "clock24": False, "names": "en", "alerts": True, "alert_open": False,
                        "remind": 0, "large": False, "contrast": True}
        old_log = {"2026-12-02": {"Dhuhr": {"done": True, "at": "2026-12-02T16:32:43.417491"},
                                  "Asr": {"done": True, "at": "2026-12-02T16:32:44.492320"}}}
        env = Env(settings=old_settings, history=old_log)
        log_path = os.path.join(env.dir, "prayer_log.json")
        with open(log_path, "rb") as f:
            before = f.read()
        try:
            self.assertEqual(env.c.store.settings["school"], 1)
            self.assertEqual(env.c.place()["name"], "Makkah")
            for v in ("home", "location", "settings", "home"):
                env.event("nav:" + v)
            env.event("set:clock", {"index": 1})
            with open(log_path, "rb") as f:
                self.assertEqual(f.read(), before, "old prayer records must stay untouched")
        finally:
            env.close()

    def test_corrupt_and_invalid_data(self):
        env = Env(settings={"method": 999, "school": "x", "remind": 7, "adjust": {"Fajr": 500},
                            "place": {"lat": "nope"}, "places": "bad", "clock24": "yes"},
                  history="{ not json")
        try:
            s = env.c.store.settings
            self.assertEqual((s["method"], s["school"], s["remind"], s["adjust"]["Fajr"], s["place"]),
                             (3, 0, 10, 0, None))
            env.c.draw()
            ScreenTests.check(ScreenTests(), env.page()["view"], "corrupt")
        finally:
            env.close()

    def test_offline_everything_still_works(self):
        env = Env()   # no location, every request fails
        try:
            env.c.maintain(force=True)
            env.pump()
            self.assertIn("ip", env.c.errors)
            view_text = " ".join(texts(env.page()["view"]))
            self.assertIn("Set your location", view_text)
            self.assertIn("No internet connection", view_text)
            env.event("nav:location")
            env.event("loc:search", "Cairo", kind="submit")
            self.assertEqual(env.c.search["status"], "error")
            self.assertIn("Check your connection", " ".join(texts(env.page()["view"])))
            # Hijri falls back to the tabular calendar.
            self.assertIn("AH", env.c.hijri_text())
            # Automatic location off + saved city: works with no network at all.
            env.network["search_places"] = [CAIRO]
            env.event("loc:search", "Cairo", kind="submit")
            env.event("res:0")
            self.assertEqual(env.c.place()["name"], "Cairo")
            self.assertEqual(env.c.offset_source, "guess")      # offset lookup failed offline
            self.assertIsNotNone(env.c.model())
            self.assertIn("PC time zone", " ".join(texts(env.page()["view"])))
        finally:
            env.close()

    def test_stale_search_results_are_ignored(self):
        import threading
        gate = threading.Event()

        def slow(q):
            if q == "old":
                gate.wait(2)
                return [MAKKAH]
            return [CAIRO]
        env = Env(network={"search_places": slow})
        try:
            env.c.on_event({"type": "event", "id": "loc:search", "value": "old"})
            env.c.on_event({"type": "event", "id": "loc:search", "value": "new"})
            msg = env.app._inbox.get(timeout=2)      # "new" finishes first
            env.c.on_bg(msg)
            gate.set()
            msg = env.app._inbox.get(timeout=2)      # then the stale "old"
            env.c.on_bg(msg)
            self.assertEqual([r["name"] for r in env.c.search["results"]], ["Cairo"])
        finally:
            env.close()

    def test_locations_and_auto_toggle(self):
        env = Env(network={"place_from_ip": MAKKAH, "utc_offset": 7200, "search_places": [CAIRO]})
        try:
            env.c.maintain(force=True)
            env.pump()
            self.assertEqual((env.c.place()["name"], env.c.place_mode()), ("Makkah", "auto"))
            env.event("nav:location")
            env.event("loc:search", "Cairo", kind="submit")
            env.event("res:0")
            self.assertEqual((env.c.place()["name"], env.c.place_mode()), ("Cairo", "manual"))
            self.assertFalse(env.c.store.settings["auto"])
            self.assertEqual(env.c.offset, 7200)                 # Cairo's own offset, not the PC's
            self.assertEqual(env.c.now.hour, 14)                 # 12:15 UTC -> 14:15 in Cairo
            env.event("loc:auto", True, kind="change")
            self.assertEqual(env.c.place()["name"], "Makkah")
            env.event("saved:0")
            self.assertEqual(env.c.place()["name"], "Cairo")
            env.event("forget:0")
            self.assertEqual(len(env.c.store.settings["places"]), 0)
            self.assertIsNone(env.c.store.settings["place"])
            self.assertTrue(env.c.store.settings["auto"])        # falls back to automatic
            self.assertEqual(env.c.place()["name"], "Makkah")
        finally:
            env.close()

    def test_method_change_recalculates_immediately(self):
        env = Env(settings=MANUAL)
        try:
            before = env.c.model()["today"]["Fajr"]
            env.event("method:2")                                 # ISNA: 15 degrees, later Fajr
            after = env.c.model()["today"]["Fajr"]
            self.assertGreater(after, before)
            env.event("set:school", {"index": 0})
            self.assertEqual(env.c.store.settings["school"], 0)
        finally:
            env.close()

    def test_midnight_rollover(self):
        env = Env(settings=MANUAL, utc=datetime(2026, 12, 2, 20, 59, 50, tzinfo=timezone.utc))  # 23:59:50
        try:
            self.assertEqual(env.c.today, date(2026, 12, 2))
            env.c.draw()
            self.assertIn("Wednesday, 2 December 2026", texts(env.page()["view"]))
            env.utc = datetime(2026, 12, 2, 21, 0, 5, tzinfo=timezone.utc)                        # 00:00:05
            env.c.tick()
            env.pump()
            self.assertEqual(env.c.today, date(2026, 12, 3))
            nxt = env.c.model()["next"]
            self.assertEqual((nxt["name"], nxt["dt"].date()), ("Fajr", date(2026, 12, 3)))
            self.assertIn("Thursday, 3 December 2026", texts(env.page()["view"]))
        finally:
            env.close()

    def test_reminders_fire_once(self):
        # Asr in Makkah at 16:02 local (13:02 UTC). Reminder 10 minutes before.
        env = Env(settings=dict(MANUAL, remind=10), utc=datetime(2026, 12, 2, 12, 52, 30, tzinfo=timezone.utc))
        try:
            env.c.tick()
            self.assertEqual(env.sent.last("badge")["badge"], {"kind": "pulse"})
            self.assertTrue(env.c.notice and "Asr in 10 minutes" in env.c.notice[0])
            n = len(env.c.fired)
            env.c.tick()
            self.assertEqual(len(env.c.fired), n)
            env.utc = datetime(2026, 12, 2, 13, 2, 20, tzinfo=timezone.utc)
            env.c.tick()
            self.assertEqual(env.c.alert["name"], "Asr")
            self.assertTrue(env.sent.last("active")["active"])
            env.c.draw()
            ScreenTests.check(ScreenTests(), env.page()["view"], "dashboard with alert banner")
            self.assertIn("It's time for Asr", texts(env.page()["view"]))
            env.event("alert:dismiss")
            self.assertIsNone(env.c.alert)
            self.assertFalse(env.sent.last("active")["active"])
        finally:
            env.close()

    def test_no_duplicate_sends_or_handlers(self):
        env = Env(settings=MANUAL)
        try:
            env.app.page_open = False
            env.c.draw()
            n = len(env.sent.messages)
            env.c.draw()
            self.assertEqual(len(env.sent.messages), n, "identical surfaces are not re-sent")
            self.assertEqual(env.app._events, {}, "no per-id handlers are registered")
        finally:
            env.close()


class IdMigrationTests(unittest.TestCase):
    """The id changed from "prayer" to "prayer-enhanced": settings must carry over."""

    def test_settings_carried_over_once(self):
        root = tempfile.mkdtemp(prefix="prayer-ids-")
        try:
            old, new = os.path.join(root, "prayer"), os.path.join(root, "prayer-enhanced")
            os.makedirs(old)
            with open(os.path.join(old, "settings.json"), "w", encoding="utf-8") as f:
                json.dump(MANUAL, f)
            os.makedirs(new)
            env = Env(data_dir=new)
            try:
                self.assertFalse(env.c.store.settings["auto"])
                self.assertEqual(env.c.place()["name"], "Makkah")
                self.assertTrue(os.path.exists(os.path.join(old, "settings.json")), "the old file is left alone")
            finally:
                env.close()
            # Once the new folder has settings, the old folder is never read again.
            with open(os.path.join(old, "settings.json"), "w", encoding="utf-8") as f:
                json.dump({"auto": True}, f)
            env = Env(data_dir=new)
            try:
                self.assertFalse(env.c.store.settings["auto"])
            finally:
                env.close()
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_fresh_install_without_old_data(self):
        root = tempfile.mkdtemp(prefix="prayer-ids-")
        try:
            new = os.path.join(root, "prayer-enhanced")
            os.makedirs(new)
            env = Env(data_dir=new)
            try:
                self.assertTrue(env.c.store.settings["auto"], "defaults")
                self.assertFalse(os.path.exists(os.path.join(root, "prayer")))
            finally:
                env.close()
        finally:
            shutil.rmtree(root, ignore_errors=True)


class TaskbarTests(unittest.TestCase):
    """Fenn's taskbar item, hover preview and click popup."""

    def check(self, view, where):
        ch = Checker(self, where)
        ch.walk(view)
        ch.finish()

    def test_bar_preview_popup(self):
        for settings in (MANUAL, {"auto": False}):          # with a city, and with none
            env = Env(settings=settings)
            try:
                env.c.draw()
                bar = env.sent.last("bar")
                self.assertTrue(bar["segments"], "the item is on the bar")
                self.assertEqual([m["id"] for m in bar["menu"]][0], "bar:open")
                self.check(env.sent.last("preview")["view"], "preview")
                # Fenn measures a row straight in the preview's root short and clips the card.
                self.assertNotIn("row", [k.get("type") for k in env.sent.last("preview")["view"]["children"]])
                self.assertEqual(env.sent.last("preview")["view"]["children"][-1]["type"], "spacer")
                self.check(env.sent.last("popup")["view"], "popup")
                if settings is MANUAL:
                    seg = bar["segments"][0]
                    self.assertEqual(seg["sub"], "Asr 4:02 PM")  # 15:15 in Makkah, Hanafi
                    self.assertEqual(seg["text"], "47m")
                    self.assertTrue(0 < seg["ring"] < 1)
                    self.assertIn("Prayer times", env.sent.last("popup")["title"])
            finally:
                env.close()

    def test_menu_and_hide(self):
        env = Env(settings=MANUAL)
        try:
            env.c.draw()
            env.event("bar:settings")
            self.assertEqual(env.c.view, "settings")
            self.assertTrue(any(m["type"] == "show" for m in env.sent.messages))
            self.assertNotIn("bar:hide", [m["id"] for m in env.sent.last("bar")["menu"]], "Fenn adds its own Hide")
            env.event("set:taskbar", False, "change")
            self.assertEqual(env.sent.last("bar")["segments"], [], "hidden: off the bar")
            self.assertFalse(env.c.store.settings["taskbar"])
            env.event("set:taskbar", True, "change")
            self.assertTrue(env.sent.last("bar")["segments"])
        finally:
            env.close()

    def test_popup_redraws_only_while_open(self):
        env = Env(settings=MANUAL)
        try:
            env.app.page_open = False
            env.c.draw()
            n = len([m for m in env.sent.messages if m["type"] == "popup"])
            env.utc += timedelta(minutes=1)
            env.c.refresh_clock()
            env.c.draw()
            self.assertEqual(len([m for m in env.sent.messages if m["type"] == "popup"]), n)
            env.c.on_surface({"type": "popup_open"})
            self.assertGreater(len([m for m in env.sent.messages if m["type"] == "popup"]), n)
        finally:
            env.close()


class ProtocolRun(unittest.TestCase):
    """Runs main.py exactly as Fenn does and talks to it over stdin/stdout."""

    def run_plugin(self, data_dir, lines, settle=1.5):
        env = dict(os.environ, FENN_DATA_DIR=data_dir, FENN_PLUGIN_ID="prayer-enhanced", FENN_PROTOCOL="1",
                   FENN_VERSION="0.6.3", FENN_THEME="dark", FENN_ACCENT="#7C5CFF", PYTHONIOENCODING="utf-8",
                   HTTPS_PROXY="http://127.0.0.1:9", HTTP_PROXY="http://127.0.0.1:9", NO_PROXY="")
        p = subprocess.Popen([sys.executable, "-I", "main.py"], cwd=ROOT, env=env, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        for line in lines:
            p.stdin.write((json.dumps(line, ensure_ascii=False) + "\n").encode("utf-8"))
            p.stdin.flush()
            time.sleep(0.15)
        time.sleep(settle)
        out, err = p.communicate(timeout=20)
        return [json.loads(l) for l in out.decode("utf-8").splitlines() if l.strip()], err.decode("utf-8", "replace")

    def test_protocol_offline_and_restart(self):
        d = tempfile.mkdtemp(prefix="prayer-proto-")
        try:
            with open(os.path.join(d, "settings.json"), "w", encoding="utf-8") as f:
                json.dump(MANUAL, f)
            msgs, err = self.run_plugin(d, [
                {"type": "hello", "protocol": 1, "theme": {"dark": True, "accent": "#7C5CFF"}},
                {"type": "layout", "target": "page", "width": 560, "height": 480},
                {"type": "layout", "target": "tile", "size": "wide", "width": 104, "height": 36},
                {"type": "page_open"},
                {"type": "event", "id": "nav:location", "kind": "click"},
                {"type": "event", "id": "loc:search", "kind": "submit", "value": "Cairo"},
                {"type": "event", "id": "nav:settings", "kind": "click"},
                {"type": "event", "id": "set:clock", "kind": "change", "value": {"index": 1, "label": "24-hour"}},
                {"type": "event", "id": "nav:home", "kind": "click"},
            ], settle=3)
            self.assertNotIn("Traceback", err, err)
            self.assertFalse([m for m in msgs if m["type"] == "log" and m.get("level") == "error"], msgs)
            pages = [m for m in msgs if m["type"] == "page"]
            self.assertGreaterEqual(len(pages), 5)
            for i, pg in enumerate(pages):
                ch = Checker(self, f"protocol page {i}")
                ch.walk(pg["view"])
                ch.finish()
            self.assertTrue(any(m["type"] == "tile" for m in msgs))
            # Restart: the setting survived, and no tracking file was created.
            msgs2, err2 = self.run_plugin(d, [{"type": "hello"}, {"type": "page_open"}])
            self.assertNotIn("Traceback", err2, err2)
            self.assertFalse(os.path.exists(os.path.join(d, "prayer_log.json")))
            with open(os.path.join(d, "settings.json"), encoding="utf-8") as f:
                self.assertTrue(json.load(f)["clock24"])
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
