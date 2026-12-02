"""Dashboard page and the notch tile."""

import fenn
import layout as L
from times import PRAYERS, countdown, gregorian_text
from api import place_line


def greeting(hour):
    if hour < 5:
        return "Peaceful night"
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


def location_line(c):
    """City with an honest accuracy indicator."""
    p = c.place()
    mode = c.place_mode()
    if not p:
        return L.line([fenn.icon("map-pin", size=14, color="dim"), L.caption("No location yet")],
                      L.caption("Set location", "orange", True))
    label, color = {
        "auto": ("Approximate", "teal"),
        "manual": ("Selected city", "green"),
        "fallback": ("Saved city", "orange"),
    }.get(mode, ("", "dim"))
    if c.offset_source == "guess":
        label, color = "PC time zone", "orange"
    return L.line([fenn.icon("map-pin", size=14, color="accent"), L.caption(place_line(p), "text")],
                  L.caption(label, color, True))


def next_card(c, m):
    s = c.store.settings
    nxt = m["next"]
    if not nxt:
        return L.banner("warning", ("Prayer times unavailable here today",
                                    "Try another calculation method in Settings."))
    day = nxt["dt"].date()
    name = c.name(nxt["name"], day)
    left = countdown(nxt["dt"], c.now, seconds=s["seconds"])
    when = c.clock(nxt["dt"]) + (" · tomorrow" if day != c.today else "")
    pct = round(m["progress"] * 100)
    start_name = [p for p in PRAYERS if m["today"].get(p) == nxt["start"]]
    prev_name = c.name(start_name[0]) if start_name else c.name("Isha")
    # Name and time are separate nodes: an Arabic name in the same node would reverse the time.
    since = [L.caption(prev_name), L.caption(c.clock(nxt["start"]))]
    until = [L.caption(name), L.caption(c.clock(nxt["dt"]))]
    return L.card([
        L.line([fenn.icon(L.PRAYER_ICONS.get(nxt["name"], "clock"), size=14, color="accent"),
                L.caption("NEXT PRAYER", "accent", True)]),
        L.line([
            fenn.ring(m["progress"], label=f"{pct}%", size=58, color="accent",
                      tooltip="Time passed since the previous prayer"),
            fenn.column([
                fenn.text(name, size="big", bold=True),
                L.caption("Begins at " + when, "text"),
            ], gap=2),
        ], fenn.column([
            L.caption("Starts in", "dim"),
            fenn.text(left, size="title", color="accent", bold=True, mono=True),
        ], gap=0, align="end"), gap=12),
        fenn.progress(m["progress"], color="accent"),
        L.line(since, until, gap=4),
    ], gap=8, padding=14)


def _window_end(m, prayer):
    """When a prayer's time ends: sunrise for Fajr, otherwise the next prayer."""
    if prayer == "Fajr":
        return m["today"].get("Sunrise")
    i = PRAYERS.index(prayer)
    if i + 1 < len(PRAYERS):
        return m["today"].get(PRAYERS[i + 1])
    return m["next"]["dt"] if m["next"] and m["next"]["name"] == "Fajr" else None


def prayer_row(c, m, prayer):
    dt = m["today"].get(prayer) if m else None
    is_next = bool(m and m["next"] and m["next"]["name"] == prayer and m["next"]["dt"].date() == c.today)
    is_current = bool(m and m["current"] == prayer)
    started = dt is not None and dt <= c.now

    if is_current:
        end = _window_end(m, prayer)
        status = "Now" + (" · until " + c.clock(end) if end else "")
        scolor, icolor = "accent", "accent"
    elif is_next:
        status = "Up next · in " + countdown(dt, c.now, seconds=False)
        scolor, icolor = "accent", "accent"
    elif started:
        status, scolor, icolor = "Passed", "dim", "dim"   # "faint" was unreadable on the glass background
    elif dt is None:
        status, scolor, icolor = "Set a location to see times", "dim", "dim"
    else:
        status, scolor, icolor = "Upcoming", "dim", "dim"

    highlight = is_next or is_current
    time_text = fenn.text(c.clock(dt) if dt else "--:--", bold=highlight, mono=True,
                          color="accent" if highlight else ("dim" if started else "text"))
    return L.line([
        fenn.icon(L.PRAYER_ICONS[prayer], size=20, color=icolor, fill=highlight),
        fenn.column([fenn.text(c.name(prayer), bold=True, color="dim" if started and not highlight else None),
                     L.caption(status, scolor)], gap=0),
    ], time_text, gap=10)


def schedule_card(c, m):
    from times import METHODS
    method = METHODS[c.store.settings["method"]][0]
    rows = [L.section("Today's prayers", "list-checks", L.caption(method))]
    for prayer in PRAYERS:
        rows.append(prayer_row(c, m, prayer))
        if prayer == "Fajr" and m and c.store.settings["show_sunrise"] and m["today"].get("Sunrise"):
            rows.append(L.line([fenn.icon("sun-dim", size=16, color="faint"),
                                L.caption(c.name("Sunrise"), "faint"), L.caption("· Fajr time ends", "faint")],
                               fenn.text(c.clock(m["today"]["Sunrise"]), size="small", color="faint", mono=True)))
    return L.card(rows, gap=10)


def setup_card(c):
    detecting = "ip" in c.inflight
    err = c.errors.get("ip")
    detail = ("Finding your approximate location…" if detecting else
              (err + " You can search for your city instead." if err else
               "Detect your approximate location or search for your city."))
    return L.card([
        L.line([fenn.icon("map-pin-line", size=20, color="accent"), fenn.text("Set your location", size="title", bold=True)]),
        L.note(detail),
        L.line([fenn.button("nav:location", label="Search city", icon="map-trifold", primary=True)],
               fenn.button("loc:detect", label="Detect", icon="crosshair")),
    ])


def view(c, m):
    s = c.store.settings
    blocks = []
    blocks.append(fenn.column([
        location_line(c),
        L.line([fenn.icon("calendar-blank", size=14, color="dim"), L.caption(gregorian_text(c.today), "text")],
               L.caption(c.hijri_text(), "accent")),
    ], gap=4))
    if c.notice:
        blocks.append(L.banner("info", c.notice, "accent", fenn.button("notice:close", label="OK", icon="check")))
    if c.alert:
        n = c.alert["name"]
        start = m["today"].get(n) if m else None
        blocks.append(L.banner("alarm", (f"It's time for {c.inline_name(n)}",
                                         f"The prayer time began at {c.clock(start)}." if start else ""), "accent",
                               fenn.button("alert:dismiss", label="Dismiss", icon="check")))
    if m is None:
        blocks.append(setup_card(c))
    else:
        blocks.append(next_card(c, m))
    blocks.append(schedule_card(c, m))
    if c.offset_source == "guess" and c.place():
        blocks.append(L.note("Using this PC's time zone until the city's time zone can be looked up online."))
    hdr = L.header(greeting(c.now.hour), "Assalamu alaikum", "moon-stars")
    return L.page("pg:home", hdr, blocks)


# Tile ---------------------------------------------------------------------------

def tile(c, m):
    size = c.app.tile_size or "wide"
    if not m or not m["next"]:
        if size == "small":
            return fenn.column([fenn.icon("moon-stars", size=22, color="accent")], align="center", justify="center")
        return fenn.column([
            L.line([fenn.icon("moon-stars", size=14, color="accent"), fenn.text("Prayer", size="small", bold=True)]),
            fenn.text("Set location", size="small", color="dim"),
        ], gap=2, justify="center")
    nxt = m["next"]
    name = c.name(nxt["name"], nxt["dt"].date())
    left = countdown(nxt["dt"], c.now, seconds=False)
    latin = c.inline_name(nxt["name"], nxt["dt"].date())
    tip = f"{latin} at {c.clock(nxt['dt'])} · in {left}"
    if size == "small":
        return fenn.column([fenn.ring(m["progress"], label=latin[:3], size=36, color="accent", tooltip=tip)],
                           align="center", justify="center")
    if size == "large":
        return fenn.column([
            L.line([fenn.icon(L.PRAYER_ICONS.get(nxt["name"], "clock"), size=14, color="accent"),
                    fenn.text("Next", size="small", color="dim")]),
            fenn.text(name, size="title", bold=True),
            fenn.text(c.clock(nxt["dt"]), size="body", color="accent", bold=True, mono=True),
            fenn.text("in " + left, size="small", color="dim"),
            fenn.progress(m["progress"], color="accent"),
        ], gap=2, justify="center")
    return fenn.column([
        L.line([fenn.icon(L.PRAYER_ICONS.get(nxt["name"], "clock"), size=13, color="accent"),
                fenn.text(name, size="small", bold=True)],
               fenn.text(c.clock(nxt["dt"]), size="small", color="accent", bold=True, mono=True), gap=4),
        L.line([fenn.text("in " + left, size="small", color="dim")]),
    ], gap=2, justify="center", tooltip=tip)
