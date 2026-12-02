# Changelog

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
