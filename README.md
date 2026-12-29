<p align="center">
  <img src="docs/banner.png" alt="Prayer Companion for Fenn: Every prayer. Right on your notch.">
</p>

<p align="center">
  <a href="https://fenn.click/plugins/prayer-enhanced"><b>Get it in Fenn</b></a>
  &nbsp;·&nbsp;
  <a href="https://github.com/Dhaanisali/fenn-prayer-enhanced/releases/latest"><b>Download</b></a>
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

Extract the ZIP. Place `prayer-companion.exe` and `plugin.toml` together in `%APPDATA%\Fenn\plugins\prayer-enhanced`, then restart Fenn. Keep `%APPDATA%\Fenn\plugin-data\prayer-enhanced` to retain locations, settings, adjustments, and the Hijri cache.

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
- **Today**: a greeting; a sky that follows the real time of day, with the sun or
  moon where it is now, the next prayer, a live countdown and a progress bar; the
  five prayers side by side; your city (with how accurate it is) and the Hijri and
  Gregorian dates as two small cards; and all five prayers listed with their
  times and live state (Now · until…, Up next · in…, Passed, Upcoming), plus
  sunrise. The current or next prayer sits on its own highlighted card, and
  passed prayers turn grey with a tick.
- **Location**: your city on the same sky; approximate automatic detection (you can turn it off), city search,
  up to 8 saved places, and switching between them. Manual search never depends on
  automatic detection.
- **Settings**: 12/24-hour clock, English/Arabic prayer names, live seconds, sunrise
  row, 19 calculation methods, Standard/Hanafi Asr, per-prayer adjustments (±30 min),
  Hijri day offset, reminders (5/10/15/30 min before, at prayer time, optionally
  opening Fenn), notch options (the next prayer in the top pill, and a pulse at
  prayer time), and a button to open your data folder. Every row has a coloured
  icon. Clock, Prayer names, Asr time and Remind me before are dropdowns: the
  current choice sits on a button, and clicking it lists the choices underneath.
- **Tile**: works at the small, wide and large tile sizes; wide and large show the
  same sky. The badge ring fills toward the next prayer and pulses for reminders.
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
| **Hover** | A preview card: the sky as it is now, *Next prayer*, its name and time, *Starts in…* and your city. |
| **Click** | A popup: the sky with the sun or moon where it is now, the next prayer and a live countdown with a progress bar; then the five prayers side by side, where the prayer whose time is running is marked *Now*, the next one *Next* or *Tomorrow*, and passed ones get a tick; then sunrise, the Hijri date and **Open full page**. |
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

### Build and verify

Use stable Rust with the MSVC toolchain, Visual Studio C++ Build Tools, and the Windows SDK.

```powershell
cargo test --release --locked
cargo clippy --release --locked --all-targets -- -D warnings
cargo build --release --locked
node tests/protocol.cjs
```

The executable is at `target/release/prayer-companion.exe`. Node.js runs the development harness. Set `PRAYER_PYTHON_BASELINE` to a v3.3.5 plugin folder to compare the dashboard with the Python version.

### Validation

- Compared 72 schedules and civil Hijri conversions against v3.3.5 across six locations and three dates, including polar conditions, multiple calculation methods, and different Asr settings.
- Compared dashboard times over the Fenn protocol and tested location navigation, method and time changes, persisted settings, notch badge, tile, preview, popup, and taskbar visibility.
- Tested a live Kochi city search, applied its time zone, and fetched the Umm al-Qura date into the cache.
- The interface was checked through its Fenn view data. Differences in pixel-level Windows rendering have not been assessed.

</details>

## Licence

MIT. See [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md).
