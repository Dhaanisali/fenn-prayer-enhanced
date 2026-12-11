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


def _place_card(c):
    """Where the times are for, with an honest accuracy label."""
    p = c.place()
    if not p:
        return L.card([L.line([L.badge("map-pin", L.ORANGE, 32),
                               fenn.column([fenn.text("No location", bold=True),
                                            L.caption("Set your city", "orange", True)], gap=0)], gap=10)],
                      padding=10)
    label, color = {
        "auto": ("Approximate", "teal"),
        "manual": ("Selected city", "green"),
        "fallback": ("Saved city", "orange"),
    }.get(c.place_mode(), ("", "dim"))
    if c.offset_source == "guess":
        label, color = "PC time zone", "orange"
    return L.card([L.line([L.badge("map-pin", L.ROSE, 32),
                           fenn.column([fenn.text(p["name"], bold=True),
                                        L.caption(label, color, True)], gap=0)], gap=10)],
                  padding=10, tooltip=place_line(p))


def _date_card(c):
    return L.card([L.line([L.badge("calendar-blank", L.GREEN, 32),
                           fenn.column([fenn.text(c.hijri_text(), bold=True),
                                        L.caption(c.today.strftime("%A, %d %B %Y").replace(" 0", " "))], gap=0)],
                          gap=10)],
                  padding=10, tooltip=gregorian_text(c.today))


def next_card(c, m):
    s = c.store.settings
    nxt = m["next"]
    if not nxt:
        return L.banner("warning", ("Prayer times unavailable here today",
                                    "Try another calculation method in Settings."))
    day = nxt["dt"].date()
    name = c.name(nxt["name"], day)
    col = L.PRAYER_NAMED.get(nxt["name"], "accent")
    left = countdown(nxt["dt"], c.now, seconds=s["seconds"])
    when = c.clock(nxt["dt"]) + (" · tomorrow" if day != c.today else "")
    pct = round(m["progress"] * 100)
    start_name = [p for p in PRAYERS if m["today"].get(p) == nxt["start"]]
    prev_name = c.name(start_name[0]) if start_name else c.name("Isha")
    # Name and time are separate nodes: an Arabic name in the same node would reverse the time.
    since = [fenn.icon("clock", size=12, color="dim"), L.caption(prev_name), L.caption(c.clock(nxt["start"]))]
    until = [L.caption(name, col, True), L.caption(c.clock(nxt["dt"]), col, True)]
    return L.card([
        L.line([L.prayer_badge(nxt["name"], 26), L.caption("NEXT PRAYER", col, True)],
               L.caption("Tomorrow" if day != c.today else "Today")),
        L.line([
            fenn.ring(m["progress"], label=f"{pct}%", size=62, color=col,
                      tooltip="Time passed since the previous prayer"),
            fenn.column([
                fenn.text(name, size="big", bold=True),
                L.caption("Begins at " + when, "text"),
            ], gap=2),
        ], fenn.column([
            L.caption("Starts in", "dim"),
            fenn.text(left, size="title", color=col, bold=True, mono=True),
        ], gap=0, align="end"), gap=14),
        fenn.progress(m["progress"], color=col),
        L.line(since, until, gap=4),
    ], gap=10, padding=14)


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
    col = L.PRAYER_NAMED[prayer]

    if is_current:
        end = _window_end(m, prayer)
        status, scolor = "Now" + (" · until " + c.clock(end) if end else ""), "green"
    elif is_next:
        status, scolor = "Up next · in " + countdown(dt, c.now, seconds=False), col
    elif started:
        status, scolor = "Passed", "dim"   # "faint" was unreadable on the glass background
    elif dt is None:
        status, scolor = "Set a location to see times", "dim"
    else:
        status, scolor = "Upcoming", "dim"

    highlight = is_next or is_current
    passed = started and not highlight
    time_text = fenn.text(c.clock(dt) if dt else "--:--", bold=highlight, mono=True,
                          color=col if highlight else ("dim" if passed else "text"))
    right = [fenn.icon("check-circle", size=14, color="dim")] if passed else []
    right.append(time_text)
    row = L.line([
        L.prayer_badge(prayer, 34 if highlight else 30, dim=passed),
        fenn.column([fenn.text(c.name(prayer), bold=True, color="dim" if passed else None),
                     L.caption(status, scolor, True if highlight else None)], gap=0),
    ], right, gap=10)
    # The current or next prayer sits on its own lighter card so it stands out.
    return L.card([row], padding=8) if highlight else row


def schedule_card(c, m):
    from times import METHODS
    method = METHODS[c.store.settings["method"]][0]
    rows = []
    for prayer in PRAYERS:
        rows.append(prayer_row(c, m, prayer))
        if prayer == "Fajr" and m and c.store.settings["show_sunrise"] and m["today"].get("Sunrise"):
            rows.append(L.line([L.badge("sun-dim", L.GOLD, 22),
                                L.caption(c.name("Sunrise")), L.caption("· Fajr time ends", "dim")],
                               fenn.text(c.clock(m["today"]["Sunrise"]), size="small", color="dim", mono=True),
                               gap=8))
    # The rows go in one column under the header: a row placed straight in as a card's
    # second child gets extra height in Fenn, which threw Fajr's words out of line, and so
    # does the column's first row, hence the divider first.
    return L.card([L.section("Today's prayers", "list-checks", L.caption(method)),
                   fenn.column([fenn.divider()] + rows, gap=8)], gap=12)


def setup_card(c):
    detecting = "ip" in c.inflight
    err = c.errors.get("ip")
    detail = ("Finding your approximate location…" if detecting else
              (err + " You can search for your city instead." if err else
               "Detect your approximate location or search for your city."))
    return L.card([
        L.line([L.badge("map-pin-line", L.ROSE, 36), fenn.text("Set your location", size="title", bold=True)], gap=10),
        L.note(detail),
        fenn.grid(2, [fenn.button("nav:location", label="Search city", icon="map-trifold", primary=True, width=0),
                      fenn.button("loc:detect", label="Detect", icon="crosshair", width=0)], gap=8),
    ])


def view(c, m):
    blocks = [fenn.grid(2, [_place_card(c), _date_card(c)], gap=8)]
    if c.notice:
        blocks.append(L.banner("info", c.notice, "accent", fenn.button("notice:close", label="OK", icon="check")))
    if c.alert:
        n = c.alert["name"]
        start = m["today"].get(n) if m else None
        blocks.append(L.banner("alarm", (f"It's time for {c.inline_name(n)}",
                                         f"The prayer time began at {c.clock(start)}." if start else ""), "green",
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
    col = L.PRAYER_NAMED.get(nxt["name"], "accent")
    if size == "small":
        return fenn.column([fenn.ring(m["progress"], label=latin[:3], size=36, color=col, tooltip=tip)],
                           align="center", justify="center")
    if size == "large":
        return fenn.column([
            L.line([L.prayer_badge(nxt["name"], 22), fenn.text("Next", size="small", color="dim")], gap=6),
            fenn.text(name, size="title", bold=True),
            fenn.text(c.clock(nxt["dt"]), size="body", color=col, bold=True, mono=True),
            fenn.text("in " + left, size="small", color="dim"),
            fenn.progress(m["progress"], color=col),
        ], gap=2, justify="center")
    return fenn.column([
        L.line([fenn.icon(L.PRAYER_ICONS.get(nxt["name"], "clock"), size=13, color=col, fill=True),
                fenn.text(name, size="small", bold=True)],
               fenn.text(c.clock(nxt["dt"]), size="small", color=col, bold=True, mono=True), gap=4),
        L.line([fenn.text("in " + left, size="small", color="dim")]),
    ], gap=2, justify="center", tooltip=tip)
