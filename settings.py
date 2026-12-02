"""Settings page, plus two focused sub-pages (calculation method, fine-tuning)
so the main page stays short."""

import fenn
import layout as L
from times import METHODS, METHOD_ORDER, PRAYERS
from storage import REMIND_OPTIONS
from api import place_line


def _signed(n, unit="min"):
    return f"{n:+d} {unit}" if n else f"0 {unit}"


def method_page(c):
    s = c.store.settings
    items = []
    for mid in METHOD_ORDER:
        label, fajr, isha, minutes = METHODS[mid]
        detail = f"Fajr {fajr:g}° · Isha " + (f"{isha:g} min after Maghrib" if minutes else f"{isha:g}°")
        items.append(fenn.item(f"method:{mid}", label, subtitle=detail,
                               icon="check-circle" if mid == s["method"] else "calculator",
                               trailing="Selected" if mid == s["method"] else None,
                               selected=mid == s["method"]))
    hdr = L.header("Calculation method", "Choose the convention used where you live", "calculator",
                   fenn.button("sub:back", label="Back", icon="arrow-left"))
    return L.page("pg:settings:method", hdr, [
        fenn.list_view(items),
        L.note("Times are calculated on this computer, so changing the method takes effect immediately "
               "and works offline. Umm Al-Qura uses Isha 90 minutes after Maghrib all year."),
    ])


def adjust_row(key, label, icon, value, unit="min", latin=None):
    latin = latin or label   # tooltips are sentences: keep them in Latin script
    return L.line([fenn.icon(icon, size=16, color="accent"), fenn.text(label)], [
        fenn.button(f"adj:{key}:minus", icon="minus", tooltip=f"{latin} one {unit} earlier"),
        fenn.text(_signed(value, unit), mono=True, color="accent" if value else "dim"),
        fenn.button(f"adj:{key}:plus", icon="plus", tooltip=f"{latin} one {unit} later"),
    ])


def adjust_page(c):
    s = c.store.settings
    rows = [L.section("Prayer times", "clock"),
            L.note("Minutes added to the calculated times (up to ±30).")]
    for p in PRAYERS:
        rows.append(adjust_row(p, c.name(p), L.PRAYER_ICONS[p], s["adjust"][p], latin=c.inline_name(p)))
    hijri = L.card([
        L.section("Hijri date", "calendar-blank"),
        L.note("Use this if your local moon sighting differs. Today: " + c.hijri_text()),
        adjust_row("hijri", "Day offset", "moon", s["hijri_adjust"], "day"),
    ])
    hdr = L.header("Fine-tune times", "Match your local mosque timetable", "sliders-horizontal",
                   fenn.button("sub:back", label="Back", icon="arrow-left"))
    return L.page("pg:settings:adjust", hdr, [
        L.card(rows),
        hijri,
        L.line([fenn.button("adj:reset:all", label="Reset all", icon="arrow-clockwise")]),
    ])


def view(c):
    if c.sub == "method":
        return method_page(c)
    if c.sub == "adjust":
        return adjust_page(c)
    s = c.store.settings
    adjusted = sum(1 for v in s["adjust"].values() if v) + (1 if s["hijri_adjust"] else 0)

    display = L.card([
        L.section("Display", "eye"),
        L.labelled("Clock", fenn.chips("set:clock", ["12-hour", "24-hour"], selected=1 if s["clock24"] else 0)),
        L.labelled("Prayer names", fenn.chips("set:names", ["English", "العربية"], selected=1 if s["names"] == "ar" else 0)),
        L.toggle_line("set:seconds", s["seconds"], "Live seconds in countdown"),
        L.toggle_line("set:show_sunrise", s["show_sunrise"], "Show sunrise time", "When the Fajr time ends"),
        L.toggle_line("set:taskbar", s["taskbar"], "Show on Fenn's taskbar",
                      "Countdown on the bar, schedule on click"),
        L.toggle_line("set:notch", s["notch"], "Next prayer on the notch",
                      "The name and countdown ring in the top pill"),
        L.toggle_line("set:notch_pulse", s["notch_pulse"], "Pulse at prayer time",
                      "The top pill pulses when a prayer begins"),
        L.note("Colours follow Fenn's theme and accent colour automatically."),
    ], gap=10)

    calc = L.card([
        L.section("Prayer calculation", "calculator"),
        L.labelled("Asr time", fenn.chips("set:school", ["Standard", "Hanafi"], selected=s["school"]),
                   "Hanafi starts Asr later (shadow twice an object's length)."),
        L.line([fenn.column([fenn.text("Method"), L.caption(METHODS[s["method"]][0])], gap=0)],
               fenn.button("set:method", label="Change", icon="list")),
        L.line([fenn.column([fenn.text("Time adjustments"),
                             L.caption(f"{adjusted} adjusted" if adjusted else "All as calculated")], gap=0)],
               fenn.button("set:adjust", label="Adjust", icon="sliders-horizontal")),
    ], gap=10)

    remind = [
        L.section("Reminders", "alarm"),
        L.toggle_line("set:alerts", s["alerts"], "Prayer reminders", "Shown on Fenn's notch"),
    ]
    if s["alerts"]:
        labels = ["Off"] + [f"{m} min" for m in REMIND_OPTIONS[1:]]
        remind += [
            L.labelled("Remind me before", fenn.chips("set:remind", labels,
                                                      selected=REMIND_OPTIONS.index(s["remind"]))),
            L.toggle_line("set:at_time", s["at_time"], "Alert when a prayer time begins"),
            L.toggle_line("set:open_on_alert", s["open_on_alert"], "Open Fenn at prayer time",
                          "Shows this page when the time begins"),
        ]
    reminders = L.card(remind, gap=10)

    p = c.place()
    location = L.card([
        L.section("Location", "map-pin"),
        L.toggle_line("set:auto", s["auto"], "Automatic location", "Approximate, from your connection"),
        L.line([fenn.column([fenn.text("Current city"), L.caption(place_line(p) if p else "Not set")], gap=0)],
               fenn.button("nav:location", label="Choose city", icon="map-trifold")),
    ], gap=10)

    data = L.card([
        L.section("Your data", "bookmark-simple"),
        L.note("Settings and saved places are kept on this computer, including across updates."),
        L.line([fenn.column([fenn.text("Data folder"), L.caption("plugin-data\\prayer-enhanced")], gap=0)],
               fenn.button("data:open", label="Open folder", icon="list")),
    ], gap=8)

    hdr = L.header("Settings", "Display, calculation, reminders and location", "gear")
    return L.page("pg:settings", hdr, [display, calc, reminders, location, data])
