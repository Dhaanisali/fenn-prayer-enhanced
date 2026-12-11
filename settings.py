"""Settings page, plus two focused sub-pages (calculation method, fine-tuning)
so the main page stays short."""

import fenn
import layout as L
from times import METHODS, METHOD_ORDER, PRAYERS
from storage import REMIND_OPTIONS
from api import place_line


def _signed(n, unit="min"):
    return f"{n:+d} {unit}" if n else f"0 {unit}"


def dropdown(c, key, label, icon, colour, options, selected, hint=None):
    """A dropdown built from Fenn's parts: the current choice on a button with a caret,
    and, while it is open, the choices as a list underneath (Fenn has no select control)."""
    is_open = c.dropdown == key
    btn = fenn.button(f"dd:{key}", label=options[selected], icon="caret-up-down",
                      primary=True if is_open else None, tooltip=("Close " if is_open else "Choose ") + label.lower())
    row = L.setting(label, hint, btn, icon, colour)
    if not is_open:
        return row
    # Every option has an icon (a tick on the chosen one) so their words line up.
    items = [fenn.item(f"pick:{key}:{i}", opt, icon="check-circle" if i == selected else icon,
                       selected=True if i == selected else None)
             for i, opt in enumerate(options)]
    return fenn.column([row, fenn.list_view(items)], gap=6)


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


def adjust_row(key, label, icon, value, unit="min", latin=None, colour=None):
    latin = latin or label   # tooltips are sentences: keep them in Latin script
    return L.line([L.badge(icon, colour, 26), fenn.text(label)], [
        fenn.button(f"adj:{key}:minus", icon="minus", tooltip=f"{latin} one {unit} earlier"),
        fenn.text(_signed(value, unit), mono=True, color="accent" if value else "dim"),
        fenn.button(f"adj:{key}:plus", icon="plus", tooltip=f"{latin} one {unit} later"),
    ])


def adjust_page(c):
    s = c.store.settings
    rows = [L.section("Prayer times", "clock"),
            L.note("Minutes added to the calculated times (up to ±30).")]
    for p in PRAYERS:
        rows.append(adjust_row(p, c.name(p), L.PRAYER_ICONS[p], s["adjust"][p], latin=c.inline_name(p),
                               colour=L.PRAYER_HEX[p]))
    hijri = L.card([
        L.section("Hijri date", "calendar-blank"),
        L.note("Use this if your local moon sighting differs. Today: " + c.hijri_text()),
        adjust_row("hijri", "Day offset", "moon", s["hijri_adjust"], "day", colour=L.GREEN),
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
        # One column, so the card's second child is never a button row (rule 6 in layout.py).
        fenn.column([
            dropdown(c, "clock", "Clock", "clock", L.BLUE, ["12-hour", "24-hour"], 1 if s["clock24"] else 0,
                     "How prayer times are written"),
            dropdown(c, "names", "Prayer names", "translate", L.GREEN, ["English", "العربية"],
                     1 if s["names"] == "ar" else 0, "English or Arabic"),
        ], gap=10),
        L.toggle_line("set:seconds", s["seconds"], "Live seconds in countdown", None, "timer", L.BLUE),
        L.toggle_line("set:show_sunrise", s["show_sunrise"], "Show sunrise time", "When the Fajr time ends",
                      "sun-dim", L.GOLD),
        L.toggle_line("set:taskbar", s["taskbar"], "Show on Fenn's taskbar",
                      "Countdown on the bar, schedule on click", "clock-countdown", L.TEAL),
        L.toggle_line("set:notch", s["notch"], "Next prayer on the notch",
                      "The name and countdown ring in the top pill", "moon-stars", L.VIOLET),
        L.toggle_line("set:notch_pulse", s["notch_pulse"], "Pulse at prayer time",
                      "The top pill pulses when a prayer begins", "bell-simple-ringing", L.ORANGE),
        L.note("Colours follow Fenn's theme and accent colour automatically."),
    ], gap=10)

    calc = L.card([
        L.section("Prayer calculation", "calculator"),
        # Text first: seen on screen, a button row as the first row under a card's
        # heading drops below centre, even inside a column.
        L.note("How prayer times are worked out for your city."),
        fenn.column([
            dropdown(c, "school", "Asr time", "cloud-sun", L.TEAL, ["Standard", "Hanafi"], s["school"],
                     "Hanafi starts Asr later"),
            L.setting("Method", METHODS[s["method"]][0], fenn.button("set:method", label="Change", icon="list"),
                      "calculator", L.VIOLET),
            L.setting("Time adjustments", f"{adjusted} adjusted" if adjusted else "All as calculated",
                      fenn.button("set:adjust", label="Adjust", icon="sliders-horizontal"), "sliders-horizontal",
                      L.BLUE),
        ], gap=10),
    ], gap=10)

    remind = [
        L.toggle_line("set:alerts", s["alerts"], "Prayer reminders", "Shown on Fenn's notch", "bell-simple-ringing", L.ORANGE),
    ]
    if s["alerts"]:
        labels = ["Off"] + [f"{m} min" for m in REMIND_OPTIONS[1:]]
        remind += [
            dropdown(c, "remind", "Remind me before", "hourglass-medium", L.GOLD, labels,
                     REMIND_OPTIONS.index(s["remind"]), "Before each prayer begins"),
            L.toggle_line("set:at_time", s["at_time"], "Alert when a prayer time begins", None, "alarm", L.ROSE),
            L.toggle_line("set:open_on_alert", s["open_on_alert"], "Open Fenn at prayer time",
                          "Shows this page when the time begins", "eye", L.BLUE),
        ]
    # The rows go in one column under the header: a control row placed straight in as a
    # card's second child gets extra height in Fenn and its words drift above its icon.
    reminders = L.card([L.section("Reminders", "alarm"), fenn.column([fenn.divider()] + remind, gap=10)], gap=10)

    p = c.place()
    location = L.card([
        L.section("Location", "map-pin"),
        fenn.column([
            L.toggle_line("set:auto", s["auto"], "Automatic location", "Approximate, from your connection",
                          "crosshair", L.TEAL),
            L.setting("Current city", place_line(p) if p else "Not set",
                      fenn.button("nav:location", label="Choose city", icon="map-trifold"), "map-pin", L.ROSE),
        ], gap=10),
    ], gap=10)

    data = L.card([
        L.section("Your data", "folder-open"),
        L.note("Settings and saved places are kept on this computer, including across updates."),
        L.setting("Data folder", "plugin-data" + chr(92) + "prayer-enhanced",
                  fenn.button("data:open", label="Open folder", icon="folder-open"), "folder-open", L.GOLD),
    ], gap=8)

    hdr = L.header("Settings", "Display, calculation, reminders and location", "gear")
    return L.page("pg:settings", hdr, [display, calc, reminders, location, data])
