<div align="center">

# tir

**Iran's calendar in your terminal.**<br>
Jalali, Gregorian and Hijri dates, official holidays, date conversion and prayer times,
powered by [time.ir](https://www.time.ir).

[![CI](https://github.com/Abolfazlrwm/tir/actions/workflows/ci.yml/badge.svg)](https://github.com/Abolfazlrwm/tir/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Abolfazlrwm/tir?color=8a63d2)](https://github.com/Abolfazlrwm/tir/releases/latest)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab)
![Platforms](https://img.shields.io/badge/platforms-Linux%20%7C%20macOS%20%7C%20Windows-0a7bbb)
![Dependencies](https://img.shields.io/badge/dependencies-none-2ea44f)
[![License](https://img.shields.io/badge/license-BSD--3--Clause-blue)](LICENSE)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Website](https://img.shields.io/badge/website-abolfazlrwm.github.io%2Ftir-7aa2f7)](https://abolfazlrwm.github.io/tir/)

[**Website**](https://abolfazlrwm.github.io/tir/) · [**راهنمای فارسی**](README.fa.md) · [Install](#install) · [Usage](#usage) · [Scripting](#scripting-and-status-bars) · [How it works](#how-it-works) · [Changelog](CHANGELOG.md)

<img src="docs/demo.gif" alt="tir in a terminal: today's dates and calendar, the holidays, a month, a date conversion and prayer times" width="720">

</div>

## Features

- **Today at a glance**: the Jalali, Gregorian and Hijri (Qamari) dates, this month with its
  official holidays, a year progress bar, and countdowns to Nowruz, the next holiday and the next azan.
- **A live dashboard**: `tir live` shows a big clock that ticks every second, with the month and
  countdowns to the next azan, the next holiday and Nowruz.
- **Official data from time.ir**: holidays (the lunar ones too), the official Hijri date of
  every day of the year, the events of each day and the quote of the day.
- **Any month, any year**: `tir cal bahman`, `tir cal 1 1406`, `tir year`.
- **Holidays with a countdown**: `tir holidays`, in English or with the Persian titles of time.ir,
  and `tir holidays --ics` for Google Calendar, Outlook or your phone.
- **Date conversion**: `tir convert 1405/12/29`, `tir convert 2027-03-21`, `tir convert +100`,
  Persian digits included.
- **Prayer times** (Oghat-e Shar'i) of the province capitals and other cities: `tir azan shiraz`,
  `tir azan gonabad`.
- **Made for scripts**: `--json` and `--format` for status bars, prompts and widgets, with
  Persian names and digits.
- **Desktop notifications** for the quote of the day and upcoming holidays on Linux, macOS
  and Windows.
- **Works offline** with an exact Jalali calendar when time.ir cannot be reached.
- **No dependencies**: Python 3.10+ only, or the standalone Windows executable of each release.
  Typed, linted and tested on Linux, macOS and Windows.

<table>
<tr><th><code>tir live</code></th><th><code>tir year</code></th></tr>
<tr>
<td width="50%"><img src="docs/live.svg" alt="the live dashboard: a big clock, the month and countdowns" width="100%"></td>
<td width="50%"><img src="docs/year.svg" alt="the twelve months of 1405" width="100%"></td>
</tr>
<tr><th><code>tir convert 1405/12/29</code></th><th><code>tir azan shiraz</code></th></tr>
<tr>
<td><img src="docs/convert.svg" alt="a date in the three calendars" width="62%"></td>
<td><img src="docs/azan.svg" alt="the prayer times of Shiraz" width="100%"></td>
</tr>
<tr><th colspan="2"><code>tir holidays</code></th></tr>
<tr><td colspan="2"><img src="docs/holidays.svg" alt="the official holidays of 1405 with a countdown" width="100%"></td></tr>
</table>

## Install

With [pipx](https://pipx.pypa.io) (recommended, on every system):

```sh
pipx install git+https://github.com/Abolfazlrwm/tir
```

With pip (on Windows, `py` works in place of `python`):

```sh
python -m pip install git+https://github.com/Abolfazlrwm/tir
```

Without Git:

```sh
python -m pip install https://github.com/Abolfazlrwm/tir/archive/refs/heads/main.zip
```

Each [release](https://github.com/Abolfazlrwm/tir/releases/latest) also has a wheel to install with
`python -m pip install tir-*.whl`, and **a standalone Windows executable**
(`tir-*-windows-x64.exe`) for computers without Python: rename it to `tir.exe` and run it in a terminal.

Then run `tir`. If the command is not found after a pip install, the `Scripts` (or `bin`)
folder of Python is not on your `PATH`; `python -m tir` always works.
Upgrade with `pipx upgrade tir`, remove with `pipx uninstall tir` (or `python -m pip uninstall tir`).

## Usage

| Command | Shows |
| --- | --- |
| `tir` | today: the dates, this month, the year progress, the next holiday and the next azan |
| `tir cal [MONTH] [YEAR]` | a month: `tir cal 11`, `tir cal bahman`, `tir cal 1 1406` (`-e` lists its events) |
| `tir year [YEAR]` | the twelve months of a year |
| `tir holidays [YEAR]` | the official holidays, with a countdown (`--fa` for the Persian titles) |
| `tir holidays --ics FILE` | the holidays as an iCalendar file for Google Calendar, Outlook or a phone |
| `tir convert DATE` | a date in the three calendars: `1405/10/10`, `2026-12-31`, `today`, `tomorrow`, `+N` |
| `tir azan [CITY]` | the prayer times of a city (`--list` for the cities, `-d` for another day) |
| `tir live [CITY]` | a live dashboard: a big clock and countdowns, updated every second (Ctrl+C quits) |

Options of `tir` itself; the original `tir` had most of them, and they work the same way:

| Option | Effect |
| --- | --- |
| `-s`, `-g`, `-l` | hide the solar (Jalali), Gregorian or lunar (Hijri) date |
| `-t`, `-c`, `-i` | hide the time, the calendar, or the year progress, next holiday and next azan |
| `-e` | show today's events and occasions |
| `-q`, `-H` | no notification of the quote, or of holidays tomorrow and the day after |
| `--style modern\|classic\|compact` | the look of the calendar; `classic` is the original one |
| `-j`, `--json` | today's data as JSON |
| `-f FORMAT`, `-p` | one line in your own format, optionally with Persian digits |

Options of every command: `-C` (no colors), `--ascii` (no box-drawing characters),
`-o` (offline), `-u` (download today's data again). `tir -h` and `tir COMMAND -h` show them all.

Without colors (`-C`, or when the output is not a terminal), `[10]` marks today and `*16*` an
official holiday.

## Scripting and status bars

`--format` fills a template with today's values; `-p` writes its digits in Persian:

```console
$ tir -f "{weekday_fa} {jd} {jmonth_fa} {jy}" -p
پنج‌شنبه ۱۰ دی ۱۴۰۵
$ tir -f "{date} · {hd} {hmonth} · {nowruz} days to Nowruz"
1405/10/10 · 21 Rajab · 80 days to Nowruz
$ tir --json | jq -r .next_holiday.name
Mab'ath
```

| Fields | Example |
| --- | --- |
| `{date}`, `{jy}`, `{jm}`, `{jd}` | `1405/10/10`, `1405`, `10`, `10` (`{jm:02d}` pads with zeros) |
| `{jmonth}`, `{jmonth_fa}` | `Dey`, `دی` |
| `{weekday}`, `{weekday_en}`, `{weekday_fa}` | `5-Shanbeh`, `Thursday`, `پنج‌شنبه` |
| `{gdate}`, `{gy}`, `{gm}`, `{gd}`, `{gmonth}`, `{gmonth_fa}` | `2026-12-31`, `December`, `دسامبر` |
| `{hdate}`, `{hy}`, `{hm}`, `{hd}`, `{hmonth}`, `{hmonth_fa}` | `1448/07/21`, `Rajab`, `رجب` |
| `{season}`, `{season_en}`, `{season_fa}` | `Zemestan`, `Winter`, `زمستان` |
| `{doy}`, `{days_in_year}`, `{progress}`, `{nowruz}` | `286`, `365`, `78` (percent), `80` (days) |
| `{time}`, `{hour}`, `{minute}` | `16:08` |
| `{azan}`, `{azan_fa}`, `{azan_time}`, `{azan_in}`, `{city}` | the next azan in `TIR_CITY`: `Azan-e Zohr`, `اذان ظهر`, `11:39`, `4h 40m`, `Gonabad` |

The data is cached for the day, so these calls are instant after the first one. A few ideas:

```sh
# tmux
set -g status-right '#(tir -f "{weekday_fa} {jd} {jmonth_fa}" -p)'
```

```jsonc
// Waybar
"custom/jalali": { "exec": "tir -f '{jd} {jmonth_fa}' -p", "interval": 600 }
```

tir is also a small Python library:

```python
>>> import datetime, tir
>>> tir.from_gregorian(datetime.date(2026, 12, 31))
(1405, 10, 10)
>>> tir.to_gregorian(1405, 1, 1)
datetime.date(2026, 3, 21)
>>> tir.is_leap(1403), tir.nowruz(1406)
(True, datetime.date(2027, 3, 21))
```

## Configuration

| Environment variable | Effect |
| --- | --- |
| `TIR_CITY` | your city, for the next azan of `tir` and `tir live` and for `tir azan`: e.g. `gonabad` or `گناباد` |
| `TIR_CACHE_DIR` | where the cache is kept |
| `NO_COLOR` | no colors |
| `FORCE_COLOR` | colors even when the output is not a terminal |

To change the colors, edit `THEME` in [`tir/style.py`](tir/style.py).

## How it works

- **time.ir** is a Next.js site. tir reads the JSON that its pages embed (the home page, the
  yearly calendar and the prayer times), not their HTML, whose class names change with every
  deployment. Each page is downloaded at most once a day and kept in `~/.cache/tir` on Linux,
  `~/Library/Caches/tir` on macOS and `%LOCALAPPDATA%\tir` on Windows.
- **Offline**: when time.ir cannot be reached, or its pages change, tir says so and computes
  the Jalali calendar itself (`-o` asks for that). It is exact from 1210 to 1633 (1831 to 2255)
  but knows only Fridays and the fixed solar holidays: lunar holidays depend on the moon.
- **Hijri dates** are official: they come from the yearly calendar of time.ir, which covers the
  current Jalali year.
- **Prayer times** of Tehran are the official ones of time.ir. Other cities are computed with
  the method of the Institute of Geophysics of the University of Tehran (Fajr 17.7°, Maghrib
  4.5°); for Tehran, the computed times are within a minute of time.ir's.
- **Notifications** use `notify-send` on Linux and BSD (`sudo apt install libnotify-bin`),
  `osascript` on macOS and Windows PowerShell toasts on Windows 10 and 11.
- **Persian text** (`-e`, `--fa`) needs a terminal that handles right-to-left text, such as
  GNOME Terminal or Konsole; everything else is written in Latin letters and works everywhere.

## Development

```sh
git clone https://github.com/Abolfazlrwm/tir && cd tir
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
python -m unittest discover -s tests -v            # no network needed
ruff check . && ruff format --check . && mypy
python scripts/screenshots.py                      # redraws docs/*.svg
```

See [CONTRIBUTING.md](CONTRIBUTING.md). Releases are built by GitHub Actions when a `v*` tag is pushed, and the
[website](https://abolfazlrwm.github.io/tir/) (`site/`) is published to GitHub Pages on every change.

## Credits and license

- tir was written by [Pouriya Jahanbakhsh](https://github.com/pouriya/tir) (2017–2020); this
  project continues it, with its history.
- Dates, holidays, events, quotes and the prayer times of Tehran come from
  [time.ir](https://www.time.ir). This project is not affiliated with time.ir.
- BSD 3-Clause license, see [LICENSE](LICENSE).
