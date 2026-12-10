"""Fenn's taskbar: the bar item, its hover preview and its click popup.

Fenn draws all three itself from JSON messages, the same way it draws the tile
and the page (enabled by the [taskbar] table in plugin.toml):

    {"type": "bar", "segments": [...], "tooltip": ..., "menu": [...]}
    {"type": "popup", "view": ..., "title": ...}      opens on a click
    {"type": "preview", "view": ...}                  shows on hover

Fenn tells us about it with "taskbar" (on/off), "popup_open"/"popup_close" and
"preview_open"/"preview_close". Picks in the right-click menu arrive as normal
"event" messages carrying the menu item's id.
"""

import fenn
import layout as L
from times import PRAYERS, countdown
from api import place_line

PREVIEW_WIDTH = 280   # keep in step with plugin.toml [taskbar]
POPUP_WIDTH = 360
PREVIEW_ROOM = 14     # blank space under the hover card, see preview()

MENU = [
    {"id": "bar:open", "label": "Open Prayer Companion", "icon": "moon-stars"},
    {"id": "bar:location", "label": "Choose city", "icon": "map-pin"},
    {"id": "bar:settings", "label": "Settings", "icon": "gear"},
    {"id": "bar:hide", "label": "Hide from taskbar", "icon": "x-circle"},
]


def _segment(text, icon=None, sub=None, color=None, ring=None):
    """One piece of a taskbar item (the same fields as fenn.segment in newer helpers)."""
    seg = {"text": str(text), "icon": icon, "sub": sub, "color": color, "ring": ring}
    return {k: v for k, v in seg.items() if v is not None}


def _now_name(c):
    return c.inline_name(c.alert["name"]) if c.alert else None


def bar(c, m):
    """The item on the bar: an icon ringed by progress, the countdown and, under it, the prayer."""
    if not m or not m["next"]:
        return {"type": "bar", "segments": [_segment("Prayer", "moon-stars", sub="Set a city", color="orange")],
                "tooltip": "Prayer Companion · choose your city", "menu": MENU}
    nxt = m["next"]
    day = nxt["dt"].date()
    name = c.inline_name(nxt["name"], day)   # Latin: Arabic would reverse the time beside it
    when = c.clock(nxt["dt"])
    now = _now_name(c)
    if now:
        seg = _segment("Now", L.PRAYER_ICONS.get(c.alert["name"], "moon-stars"), sub=f"Time for {now}",
                       color="green", ring=1.0)
        tip = f"It's time for {now} · next {name} at {when}"
    else:
        left = countdown(nxt["dt"], c.now, seconds=False)
        seg = _segment(left, L.PRAYER_ICONS.get(nxt["name"], "moon-stars"), sub=f"{name} {when}",
                       color="accent", ring=round(m["progress"], 3))
        tip = f"{name} at {when}" + (" tomorrow" if day != c.today else "") + f" · in {left}"
    return {"type": "bar", "segments": [seg], "tooltip": tip + " · Right-click for more", "menu": MENU}


def preview(c, m):
    """The hover card. Seen on screen in Fenn 0.7.0: a row placed straight in the preview's
    root column is drawn taller than Fenn measures it, which cut off the card's bottom row.
    So the rows sit one column in. That alone still clips the last line, so a
    spacer under them gives the card room Fenn does count."""
    return fenn.column([_preview(c, m), fenn.spacer(size=PREVIEW_ROOM)], gap=0)


def _preview(c, m):
    """Hover card: the next prayer, a big countdown and how far along the wait is."""
    if not m or not m["next"]:
        return fenn.column([
            L.line([L.badge("moon-stars", None, 26), fenn.text("Prayer Companion", bold=True)], gap=8),
            L.note("Click to choose your city and see today's prayer times."),
        ], gap=6)
    nxt = m["next"]
    day = nxt["dt"].date()
    left = countdown(nxt["dt"], c.now, seconds=False)
    p = c.place()
    col = L.PRAYER_NAMED.get(nxt["name"], "accent")
    return fenn.column([
        L.line([L.prayer_badge(nxt["name"], 22), L.caption("NEXT PRAYER", col, True)],
               L.caption("Tomorrow" if day != c.today else "Today"), gap=6),
        L.line([fenn.text(c.name(nxt["name"], day), size="big", bold=True)],
               fenn.text(c.clock(nxt["dt"]), size="title", color=col, bold=True, mono=True)),
        fenn.progress(m["progress"], color=col),
        L.line([L.caption("Starts in " + left, "text")], L.caption(p["name"] if p else "")),    ], gap=6)


def _row(c, m, prayer):
    dt = m["today"].get(prayer)
    nxt = m["next"]
    is_next = bool(nxt and nxt["name"] == prayer and nxt["dt"].date() == c.today)
    is_current = m["current"] == prayer
    passed = dt is not None and dt <= c.now and not is_current
    hl = is_next or is_current
    col = L.PRAYER_NAMED[prayer]
    if is_current:
        tag = L.caption("Now", "green", True)
    elif is_next:
        tag = L.caption("in " + countdown(dt, c.now, seconds=False), col, True)
    else:
        tag = fenn.icon("check-circle", size=13, color="dim") if passed else None
    return L.line([
        L.prayer_badge(prayer, 26, dim=passed),
        fenn.text(c.name(prayer), bold=hl, color="dim" if passed else None),
    ], [tag, fenn.text(c.clock(dt), mono=True, bold=hl,
                       color=col if hl else ("dim" if passed else "text"))], gap=10)


def popup(c, m):
    """Click panel: a countdown card and today's five prayers. Returns (view, title)."""
    if not m or not m["next"]:
        return fenn.column([
            L.note("Choose your city to see today's prayer times."),
            fenn.button("bar:location", label="Choose city", icon="map-trifold", primary=True, width=0),
        ], gap=10), "Prayer times"
    s = c.store.settings
    nxt = m["next"]
    day = nxt["dt"].date()
    left = countdown(nxt["dt"], c.now, seconds=s["seconds"])
    pct = round(m["progress"] * 100)
    col = L.PRAYER_NAMED.get(nxt["name"], "accent")
    head = L.card([
        L.line([
            fenn.ring(m["progress"], label=f"{pct}%", size=54, color=col),
            fenn.column([
                L.caption("Next prayer", col, True),
                fenn.text(c.name(nxt["name"], day), size="title", bold=True),
                L.caption(c.clock(nxt["dt"]) + (" · tomorrow" if day != c.today else ""), "text"),
            ], gap=0),
        ], fenn.column([L.caption("Starts in"), fenn.text(left, size="title", color=col, bold=True, mono=True)],
                       gap=0, align="end"), gap=12),
        fenn.progress(m["progress"], color=col),
    ], padding=12, gap=10)
    rows = []
    for prayer in PRAYERS:
        rows.append(_row(c, m, prayer))
        if prayer == "Fajr" and s["show_sunrise"] and m["today"].get("Sunrise"):
            rows.append(L.line([L.badge("sun-dim", L.GOLD, 20), L.caption(c.name("Sunrise"))],
                               L.caption(c.clock(m["today"]["Sunrise"])), gap=10))
    p = c.place()
    foot = L.line([fenn.icon("map-pin", size=14, color="pink", fill=True), L.caption(p["name"] if p else "", "text")],
                  [fenn.icon("calendar-blank", size=14, color="green", fill=True), L.caption(c.hijri_text(), "text")], gap=6)
    blocks = [head]
    if c.alert:
        blocks.insert(0, L.banner("alarm", (f"It's time for {_now_name(c)}", ""), "green",
                                  fenn.button("alert:dismiss", label="Dismiss", icon="check")))
    blocks += [L.card(rows, gap=8), foot,
               fenn.button("bar:open", label="Open full page", icon="house", width=0)]
    return fenn.column(blocks, gap=10), "Prayer times"
