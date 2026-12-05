<p align="center">
  <img src="docs/banner.png" alt="Prayer Companion for Fenn: Every prayer. Right on your notch.">
</p>

<p align="center">
  <a href="https://fenn.click/plugins/prayer-enhanced"><b>Get it in Fenn</b></a>
  &nbsp;·&nbsp;
  <a href="https://github.com/DhanishAli/fenn-prayer-enhanced/releases/latest"><b>Download</b></a>
  &nbsp;·&nbsp;
  <a href="CHANGELOG.md">What's new</a>
</p>

## Why you'll like it

- **Always on time.** A live countdown to the next prayer on the notch and on Fenn's taskbar.
- **Works offline.** Prayer times are calculated on your PC, with 19 methods and Standard or Hanafi Asr.
- **Your city, your way.** Automatic location, or search and save up to 8 cities.
- **Gentle reminders.** Before a prayer, when it begins, or both.
- **Colourful and tidy.** Each prayer has its own colour, in English or Arabic, 12 or 24-hour.

## A quick look

<table>
  <tr>
    <td width="33%"><img src="docs/screenshots/schedule.png" alt="Today's prayers, each in its own colour, with the next one highlighted"></td>
    <td width="33%"><img src="docs/screenshots/settings.png" alt="Settings: Clock and Prayer names dropdowns, and switches for the countdown, sunrise, taskbar and notch"></td>
    <td width="33%" align="center"><img src="docs/screenshots/taskbar-popup.png" alt="Taskbar popup: a countdown ring to Fajr and today's prayers"></td>
  </tr>
  <tr>
    <td align="center">Today's prayers</td>
    <td align="center">Settings</td>
    <td align="center">On the taskbar</td>
  </tr>
</table>

## Install

**Easiest:** open [Prayer Companion on fenn.click](https://fenn.click/plugins/prayer-enhanced) and click **Install in Fenn**.

**By hand:** download the ZIP from the [latest release](https://github.com/DhanishAli/fenn-prayer-enhanced/releases/latest), extract it into `%APPDATA%\fenn\plugins\`, then restart Fenn once.

Nothing else to install: it runs on the Python that comes with Fenn.

## Privacy

Prayer times never need the internet. The plugin goes online only for these, over HTTPS, with no account, tracking or analytics:

| When | Sent to | What is sent |
|---|---|---|
| You search for a city | `geocoding-api.open-meteo.com` | The city name you typed |
| You choose a city (at most once a day) | `api.open-meteo.com` | Its coordinates, to get its UTC offset |
| Automatic location is on (at most every 6 hours) | `get.geojs.io` | A plain request; GeoJS sees your IP address |
| Once a day | `api.aladhan.com` | Today's date, for the Hijri date |

Turn off **Automatic location** and pick your city by hand to make no location requests at all.

<details>
<summary><b>More details</b>: every feature, the taskbar, upgrading, files and tests</summary>

### More screenshots

Screenshots are of the plugin running in Fenn 0.7.0, using a demo setup with
Makkah and the Umm al-Qura method (the notch tile is from 3.2).

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/location.png" alt="Location page: active city, automatic detection and city search"></td>
    <td width="50%"><img src="docs/screenshots/saved-places.png" alt="Saved places: switch between cities"></td>
  </tr>
  <tr>
    <td align="center"><b>Location</b>: active city, automatic detection, city search</td>
    <td align="center"><b>Saved places</b>: switch cities in one click</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/settings.png" alt="Settings: Clock and Prayer names dropdowns, then switches for countdown seconds, sunrise, taskbar and notch"></td>
    <td width="50%"><img src="docs/screenshots/calculation.png" alt="Prayer calculation (Asr time dropdown, method, adjustments) and Reminders (Remind me before dropdown and switches)"></td>
  </tr>
  <tr>
    <td align="center"><b>Settings</b>: display options</td>
    <td align="center"><b>Calculation and reminders</b>: Asr time, method, adjustments, reminders</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/methods.png" alt="Calculation method picker with 19 methods"></td>
    <td width="50%" align="center"><img src="docs/screenshots/tile.png" alt="Notch tile showing the next prayer and countdown" width="174"></td>
  </tr>
  <tr>
    <td align="center"><b>19 calculation methods</b>, with angles shown</td>
    <td align="center"><b>Notch tile</b>: next prayer at a glance</td>
  </tr>
</table>

Taskbar screenshots are in [On Fenn's taskbar](#on-fenns-taskbar).

### Features

- **Colour and icons** (new in 3.3): each prayer has its own colour through the
  day (Fajr orange, Sunrise gold, Dhuhr blue, Asr teal, Maghrib pink, Isha
  purple), used for its icon, the countdown ring and the progress bar. Headers,
  sections and settings have tinted icon badges, and the rest follows Fenn's
  theme and accent colour.
- **Today**: a greeting; your city (with how accurate it is) and the Hijri and
  Gregorian dates as two small cards; the next prayer with a live countdown,
  progress ring and bar in that prayer's colour; and all five prayers with their
  times and live state (Now · until…, Up next · in…, Passed, Upcoming), plus
  sunrise. The current or next prayer sits on its own highlighted card, and
  passed prayers turn grey with a tick.
- **Location**: approximate automatic detection (you can turn it off), city search,
  up to 8 saved places, and switching between them. Manual search never depends on
  automatic detection.
- **Settings**: 12/24-hour clock, English/Arabic prayer names, live seconds, sunrise
  row, 19 calculation methods, Standard/Hanafi Asr, per-prayer adjustments (±30 min),
  Hijri day offset, reminders (5/10/15/30 min before, at prayer time, optionally
  opening Fenn), notch options (the next prayer in the top pill, and a pulse at
  prayer time), and a button to open your data folder. Every row has a coloured
  icon. Clock, Prayer names, Asr time and Remind me before are dropdowns: the
  current choice sits on a button, and clicking it lists the choices underneath.
- **Tile**: works at the small, wide and large tile sizes. The badge ring fills
  toward the next prayer and pulses for reminders.
- **Taskbar** (new in 3.2): the countdown on Fenn's glass taskbar, a preview on
  hover, today's schedule on click, and a right-click menu. See
  [On Fenn's taskbar](#on-fenns-taskbar).
- **Updates itself** (new in 3.3): copy new files over the installed ones and the
  plugin restarts within a few seconds, with no Fenn restart.

### On Fenn's taskbar

New in 3.2. The next prayer is always one glance away on Fenn's glass taskbar,
next to your other plugin items and the clock.

<p align="center">
  <img src="docs/screenshots/taskbar-bar.png" alt="Prayer Companion on Fenn's taskbar: a ring round the Fajr icon, 13m, and Fajr 5:23 AM underneath" width="140">
</p>

<table>
  <tr>
    <td width="50%" align="center"><img src="docs/screenshots/taskbar-preview.png" alt="Hover preview: next prayer Fajr at 5:23 AM today in orange, a progress bar, starts in 13m, Makkah"></td>
    <td width="50%" align="center"><img src="docs/screenshots/taskbar-popup.png" alt="Click popup: a 98% countdown ring and bar with 13m 44s to Fajr, today's prayers with coloured icons, the city, the Hijri date and Open full page" width="300"></td>
  </tr>
  <tr>
    <td align="center"><b>Hover</b>: the next prayer at a glance</td>
    <td align="center"><b>Click</b>: today's schedule with a live countdown</td>
  </tr>
</table>

#### What each part shows

| Where | What you see |
|---|---|
| **On the bar** | The next prayer's icon inside a ring that fills as its time nears, the countdown (`8h 43m`, `47m`, `<1m`), and under it the prayer and its time (`Fajr 5:22 AM`). |
| **Hover** | A preview card: *Next prayer* with *Today* or *Tomorrow*, the prayer's name, its time, a progress bar in the prayer's colour, *Starts in…* and your city. |
| **Click** | A popup: a ring and a bar showing how far through the wait you are, the next prayer and a live countdown to the second, in that prayer's colour; then today's five prayers with their coloured icons and sunrise, where the prayer whose time is running is marked *Now*, the next one *in…*, and passed ones get a tick; then your city, the Hijri date and **Open full page**. |
| **Right-click** | **Open Prayer Companion** · **Choose city** · **Settings** · **Hide from taskbar**. The first three open the notch on that page. |

#### States

| When | On the bar |
|---|---|
| Waiting for the next prayer | The countdown in your accent colour, with the ring filling up. |
| A prayer's time has begun (with *Alert when a prayer time begins* on) | A full green ring, **Now** and *Time for Isha*. The popup shows the alert with **Dismiss**. It goes back to the countdown after 20 minutes or when dismissed. |
| No city chosen yet | *Prayer · Set a city* in orange. A click opens a popup with **Choose city**. |

#### Turning it on

1. In Fenn, open **Settings › Taskbar**, turn the taskbar on, and turn on
   *Plugin items* in its *Plugins on the bar* group.
2. In the plugin, **Settings › Display › Show on Fenn's taskbar** turns the item
   on or off. It is on by default, and *Hide from taskbar* in the right-click
   menu turns it off as well.

#### Good to know

- It follows your settings: the 12/24-hour clock, *Live seconds* (the popup's
  countdown), *Show sunrise time* and, in the popup and preview, Arabic prayer
  names. The bar itself always uses Latin names, because Fenn would reverse a
  time written next to Arabic text.
- Fenn draws the item, so it uses Fenn's glass, light or dark theme and accent
  colour, and moves with the rest of the bar.
- It is light on resources. The bar changes once a minute. The popup ticks
  every second only while it is open, and the preview redraws only while you
  hover. Nothing runs in the background apart from the plugin itself.
- Fenn hides its taskbar while a full-screen app is in front; the item comes
  back with it.

### Install and upgrading in detail

1. Download `prayer-companion-3.3.3.zip` from the
   [latest release](https://github.com/DhanishAli/fenn-prayer-companion/releases/latest).
2. Install it with one of these:
   - In Fenn's plugin manager, install from a ZIP file, if your build offers this; or
   - Extract the ZIP and copy the `prayer-companion` folder into
     `%APPDATA%\fenn\plugins\`, then restart Fenn.
3. **Upgrading from an earlier Prayer plugin?** Delete or replace the old folder
   (for example `%APPDATA%\fenn\plugins\fenn-prayer-companion` or `fenn-prayer`)
   first. Two folders with the same plugin id conflict. Your settings and saved
   places are kept; they live in `%APPDATA%\fenn\plugin-data\prayer-enhanced\`.
   The plugin id is `prayer-enhanced` (it was `prayer` up to 3.2.0); on its first
   run the plugin copies your settings and saved places from the old
   `plugin-data\prayer\` folder, which it leaves untouched. Earlier
   versions kept prayer records in `prayer_log.json` there. This version never
   reads, changes or deletes that file, so delete it yourself if you don't want it.
4. Restart Fenn once, so the page opens at its full height and the taskbar item
   appears.

**Updating from 3.3.0 on:** copy the new files over the installed ones. The plugin
notices within a few seconds and restarts itself. (Coming from 3.2.x, restart Fenn
once, because the older version can't restart itself.)

### Dependencies

None. The plugin uses only the Python standard library and runs on the Python that
Fenn ships (3.13). It includes `fenn.py`, the official helper that comes with
Fenn 0.6.3.

Internet is optional and used only for:

| Purpose | Service |
|---|---|
| City search, and a selected city's UTC offset | Open-Meteo (no key) |
| Approximate location from your IP address | GeoJS (no key) |
| Umm al-Qura Hijri date | Aladhan (no key) |

Prayer times are always calculated offline. When you are offline:
- the Hijri date uses the tabular calendar (fix it with the Hijri day offset if needed);
- a newly searched city uses this PC's time zone until its own offset can be fetched.

Requests are cached and spaced out. Location is checked every 6 hours, a city's
offset and the Hijri date once a day, and a failed request waits 5 minutes before
it is tried again.

### Files

| File | Role |
|---|---|
| `plugin.toml` | Manifest (only keys Fenn 0.6.3 accepts), with the `[taskbar]` preview/popup widths |
| `main.py` | Entry point, state, navigation, events, timers, alerts, taskbar messages |
| `fenn.py` | Official Fenn 0.6.3 plugin helper |
| `layout.py` | The shared page layout, row/section/card helpers, the colour badges and prayer colours |
| `dashboard.py` | Today page and the tile |
| `taskbar.py` | Taskbar item, hover preview and click popup |
| `settings.py` | Settings page and its method/fine-tune sub-pages |
| `locations.py` | Location page |
| `times.py` | Prayer-time astronomy, Hijri dates, formatting |
| `storage.py` | Settings and saved places: validation, migration, safe saving |
| `api.py` | Network calls with timeouts and friendly errors |
| `tests/` | Test suite |
| `CHANGELOG.md` | Release history |
| `NOTICE.md` | Third-party notices (`fenn.py`, online services) |

### Notes on layout (the old blank-space bug)

Earlier versions had a large empty area above the headings on Settings and
Location. There were two causes, both confirmed:

1. The page root used `justify="top"`. Fenn 0.6.3 accepts only
   `start | center | end`. It logged `unknown variant 'top'` and **rejected every
   page message**, so the page never updated.
2. Header rows such as Back + title sat directly in a column with no spacer. In
   Fenn, a row like that stretches to the full height of the column.

Every page now goes through `layout.page()`: a single scrolling root anchored with
`justify="start"`, plus helpers that always end rows with a spacer.

Checking every screen in Fenn 0.6.3 turned up four more renderer rules. Each is
now followed, and the tests check them on every screen:

- A nested row after a spacer takes all the remaining width, so nothing gets
  right-aligned. Right-hand items go straight into the row.
- A row holding a button, placed as a card's second child, gets extra height
  and its button drops below centre.
- A text node that contains Arabic is laid out right to left as a whole, which
  reverses any Latin words or digits in it. Arabic prayer names therefore always
  sit in their own text node. Sentences, tooltips and the Hijri date use Latin
  script.
- `width=0` means full width only for buttons. Text inputs need a real width.

Fenn reads `page_size` only when it loads a plugin. After an upgrade, restart
Fenn once so the page opens at its full height.

### Tests

From the repository folder, run the suite with the Python that ships with Fenn:

```powershell
& "$env:LOCALAPPDATA\fenn\runtimes\python\python.exe" -m unittest discover -s tests -v
```

The suite checks:
- the manifest and that every module compiles;
- prayer times against Aladhan;
- every screen, and the taskbar preview and popup, against Fenn's view schema
  and the layout rules above;
- the taskbar item, its right-click menu, hiding it, and that the popup only
  redraws while it is open;
- settings persistence and offline behaviour;
- location search, including stale results;
- midnight, time zones and reminders;
- a real run of `main.py` over Fenn's stdin/stdout protocol.

</details>

## Licence

MIT. See [`LICENSE`](LICENSE). `fenn.py` is Fenn's own helper and is not covered
by the MIT licence; see [`NOTICE.md`](NOTICE.md).

Made by Dhaanis Ali. Inspired by [fenn-prayer](https://github.com/mohannadnasreldin/fenn-prayer)
and [Prayer Companion](https://github.com/FForhad/prayer-companion). Prayer-time
astronomy follows the PrayTimes method. Fenn is by Gegucha.
