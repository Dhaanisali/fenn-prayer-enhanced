# Changelog

## 4.1.0 (2026-12-29)

### Added
- **A sky on the notch and the taskbar.** The Today page, the wide and large tiles, the taskbar popup and the hover card show the day as a path over a skyline: the sun or moon sits where it is now, the sky follows the real time of day, and each prayer has its own colour. The Today page and the popup list the five prayers side by side.
- **Location and Settings match.** Both open with the sky as it is now, with your city or the page's name on it, and their cards follow the Today page. So do *Calculation method* and *Fine-tune times*.
- The taskbar item takes the next prayer's colour.

### Fixed
- **Diyanet (Türkiye)** and **Dubai** times now match the official timetables: sunrise, Dhuhr, Asr and Maghrib were up to 8 minutes off. If you corrected these yourself in *Adjust times*, set those adjustments back to 0.

## 4.0.1 (2026-12-13)

- Ported Prayer Companion to native Rust for x64 Windows and preserved the plugin ID, settings, and prayer schedules.
- Fixed stale city-search state, page reopening, and Fenn card alignment.
- Preserved the v3.3.6 taskbar preview spacing and menu behavior.

## 3.3.6 — 2026-12-11

### Fixed
- Taskbar hover preview: the bottom line could still be cut off, so there is more room under the card.
- The first row of *Today's prayers* and of Settings › *Reminders* sat above its icon.
- The taskbar right-click menu showed *Hide from taskbar* twice; Fenn's own entry is kept.

## 3.3.5 — 2026-12-11

### Fixed
- Taskbar hover preview: the bottom line was still cut off in 3.3.4. Fenn gives
  the card less height than it draws, so a short blank space now sits under it.

## 3.3.4 — 2026-12-07

### Fixed
- Taskbar hover preview: the bottom line (*Starts in…* and the city) was cut
  off. Fenn draws a row placed straight in the preview taller than it measures
  it, so the preview's rows now sit one column in, and a test checks for it.

## 3.3.3 — 2026-12-04

### Fixed
- Settings › Prayer calculation: the *Asr time* button sat below its label,
  with extra space before *Method*. A short line now opens the card. Fenn
  misplaces a button row when a card is just a heading plus one column and
  that row comes first, and a test now checks every screen for it.

## 3.3.2 — 2026-12-04

### Changed
- **Dropdowns instead of chips** in Settings for *Clock*, *Prayer names*,
  *Asr time* and *Remind me before*: each is a row with an icon and the
  current choice on a button; clicking it opens the choices underneath, and
  picking one closes it. Only one is open at a time.

### Fixed
- Rows that sat out of line: Fajr in *Today's prayers*, the *Prayer reminders*
  and *Automatic location* rows in Settings, and the *Automatic location* switch
  on the Location page (now on the section's header). Fenn gives a row extra
  height when it is a card's second child, so every card now groups such rows
  in a column, and a test checks every screen for it.

## 3.3.1 — 2026-12-04

### Fixed
- Location page: the *Detect automatically* switch row lines up with its icon
  again. The note about IP-based accuracy now sits above it.

## 3.3.0 — 2026-12-04

### Added
- **Notch toggles** in *Settings › Display*: *Next prayer on the notch* shows or
  hides the prayer name and countdown ring in Fenn's top pill, and *Pulse at
  prayer time* turns the pill's pulse on or off. Both are on by default.
- **Updates itself:** copying new files over the installed ones makes the
  plugin restart within a few seconds, with no Fenn restart.

### Changed
- **Colour and icons everywhere.** Each prayer has its own colour (Fajr orange,
  Sunrise gold, Dhuhr blue, Asr teal, Maghrib pink, Isha purple), and headers,
  sections and settings have tinted icon badges.
- Today: the city and the date are two small cards side by side; the
  next-prayer card (ring, countdown and progress bar) takes that prayer's
  colour; the current or next prayer sits on its own highlighted card, and
  passed prayers turn grey with a tick.
- Settings and Location: a coloured icon on every row.
- Taskbar popup and preview: prayer colours and icons, a *Starts in* label and a
  progress bar under the countdown.

## 3.2.1 — 2026-12-02

### Changed
- The plugin id is now `prayer-enhanced` (was `prayer`), so Fenn keeps its data
  in `plugin-data\prayer-enhanced`. On the first run the plugin copies your
  settings and saved places from the old `plugin-data\prayer` folder and leaves
  that folder untouched.

## 3.2.0 — 2026-12-02

### Added
- **Fenn taskbar item.** The countdown to the next prayer sits on Fenn's glass
  taskbar, with the prayer's icon ringed by progress and the prayer and its time
  underneath. It turns green and reads *Now* at prayer time.
- **Hover preview:** the next prayer, its time, a progress bar and your city.
- **Click popup:** a countdown ring, today's five prayers with *Now* and *in…*
  marked, sunrise, your city, the Hijri date and *Open full page*.
- **Right-click menu:** Open Prayer Companion, Choose city, Settings, Hide from
  taskbar.
- **Settings › Display › Show on Fenn's taskbar** turns the item on or off
  (on by default).
- A `[taskbar]` table in `plugin.toml` (preview and popup widths).
- Tests for the taskbar item, menu, hiding, and popup redraws.

### Changed
- The popup's countdown ticks every second only while it is open; the bar
  updates once a minute.

## 3.1.0 — 2026-12-02

### Removed
- Prayer tracking: the Done/Undo buttons, streaks, the Progress page with its
  charts, activity calendar and day editor, and the tracking header shortcut.
  An existing `prayer_log.json` from an earlier version is left untouched.

### Changed
- Each prayer row now shows its live state: *Now · until…*, *Up next · in…*,
  *Passed* or *Upcoming*.
- The "It's time for…" alert has a Dismiss button.
- The *Passed* label is easier to read on Fenn's translucent background.

## 3.0.0 — 2026-12-02

A rewrite for Fenn 0.6.3.

### Fixed
- **Pages never updated:** `justify="top"` made Fenn reject every page message.
  Fenn 0.6.3 accepts only `start`, `center` and `end`.
- **Empty space above headings on Settings and Location:** rows without a
  spacer stretched to the full column height.
- **Wrong times for a manually chosen city:** Fenn's Python has no time zone
  database, so the PC's clock was used. City offsets are now looked up.
- **Duplicate event handlers** were registered on every redraw.

### Added
- Prayer times calculated offline (19 methods, Standard/Hanafi Asr), matching
  Aladhan to the minute.
- Per-prayer time adjustments and a Hijri day offset.
- City search, saved places, and an automatic location you can turn off.
- Reminders before a prayer and when it begins, optionally opening Fenn.
- A layout shared by every page, with renderer rules checked by the tests.
