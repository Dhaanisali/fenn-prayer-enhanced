"""Location page: the active city, automatic detection, city search and
saved places. Manual search always works, whatever happens to detection."""

import fenn
import layout as L
from api import place_line
from storage import same_place


def _offset_text(seconds):
    sign = "+" if seconds >= 0 else "-"
    seconds = abs(int(seconds))
    return f"UTC{sign}{seconds // 3600:02d}:{seconds % 3600 // 60:02d}"


def active_card(c):
    p = c.place()
    mode = c.place_mode()
    if not p:
        return L.banner("map-pin-line", ("No location selected",
                                         "Search for your city below, or turn on automatic location."))
    badge, color, how = {
        "auto": ("Automatic", "teal", "Approximate location from your internet connection."),
        "manual": ("Selected", "green", "You chose this city."),
        "fallback": ("Saved city", "orange", "Automatic location isn't available yet, so your saved city is used."),
    }.get(mode, ("", "dim", ""))
    tz = {
        "device": "this PC's time zone",
        "zone": "the city's time zone",
        "api": "the city's time zone",
        "guess": "this PC's time zone until the city's can be looked up",
    }[c.offset_source]
    return L.card([
        L.line([L.badge("map-pin", L.ROSE, 42),
                fenn.column([fenn.text(p["name"], size="title", bold=True),
                             L.caption(", ".join(x for x in (p.get("region"), p.get("country")) if x) or "—")], gap=0)],
               L.caption(badge, color, True), gap=10),
        L.note(f"{how} Times use {tz} ({_offset_text(c.offset)}) · {p['lat']:.2f}, {p['lon']:.2f}"),
    ])


def auto_card(c):
    s = c.store.settings
    # A note comes second: Fenn gives a card's second child extra height when it is a
    # control row, which pushed the switch row's words above its icon (seen on screen).
    rows = [L.section("Automatic location", "crosshair"),
            L.note("Uses your IP address, so it finds your city, not your street."),
            L.toggle_line("loc:auto", s["auto"], "Detect automatically", None, "navigation-arrow", L.TEAL)]
    if s["auto"]:
        if "ip" in c.inflight:
            rows.append(L.note("Detecting your location…"))
        elif c.errors.get("ip"):
            rows.append(L.note(c.errors["ip"] + " Your saved or searched city is used meanwhile.", "orange"))
            rows.append(L.line([fenn.button("loc:detect", label="Try again", icon="arrow-clockwise")]))
        elif s["auto_place"]:
            rows.append(L.setting("Detected location", place_line(s["auto_place"]),
                                  fenn.button("loc:detect", label="Refresh", icon="crosshair"), "map-pin-area", L.TEAL))
    else:
        rows.append(L.note("Automatic detection is off. The city you choose below is used."))
    return L.card(rows)


def search_card(c):
    st = c.search
    rows = [
        L.section("Find a city", "map-trifold",
                  fenn.button("loc:clear", label="Clear", icon="x") if (st["results"] is not None or st["status"]) else None),
        # width=0 means "full width" for buttons only; an input needs a real width.
        fenn.text_input("loc:search", st["query"], hint="Type a city name and press Enter",
                        width=max(240, min(520, c.page_width - L.GUTTER - 2 * L.CARD_PAD - 8))),
    ]
    status = st["status"]
    if status == "busy":
        rows.append(L.note(f"Searching for “{st['query']}”…"))
    elif status == "short":
        rows.append(L.note("Type at least two letters."))
    elif status == "error":
        rows.append(L.note((st["error"] or "Search failed.") + " Check your connection and press Enter to retry.", "red"))
    elif st["results"] == []:
        rows.append(L.note(f"No cities match “{st['query']}”. Try another spelling."))
    elif st["results"]:
        rows.append(L.caption(f"{len(st['results'])} results · choose one", "dim"))
        rows.append(fenn.list_view([
            fenn.item(f"res:{i}", r["name"], subtitle=place_line(r) + (f" · {r['tz']}" if r.get("tz") else ""),
                      icon="map-pin")
            for i, r in enumerate(st["results"])
        ]))
    return L.card(rows)


def saved_card(c):
    s = c.store.settings
    active = c.place()
    rows = [L.section("Saved places", "bookmark-simple", L.caption(f"{len(s['places'])}/8"))]
    rows.append(L.note("Cities you choose are kept here so you can switch quickly."
                       if not s["places"] else "Choose Use to switch city."))
    for i, p in enumerate(s["places"]):
        is_active = (not s["auto"] or c.place_mode() == "fallback") and same_place(p, active)
        use = (L.caption("Active", "green", True) if is_active
               else fenn.button(f"saved:{i}", label="Use", icon="check"))
        rows.append(L.line([
            L.badge("map-pin", L.GREEN if is_active else L.GREY, 28),
            fenn.column([fenn.text(p["name"], bold=is_active), L.caption(place_line(p))], gap=0),
        ], [use, fenn.button(f"forget:{i}", icon="x-circle", tooltip="Remove " + p["name"])]))
    return L.card(rows)


def view(c):
    p = c.place()
    hdr = L.header("Location", ("Prayer times for " + p["name"]) if p else "Choose where you pray", "map-pin")
    return L.page("pg:location", hdr, [active_card(c), auto_card(c), search_card(c), saved_card(c)])
