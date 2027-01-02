<div align="center">

# tir

**Iran's calendar in your terminal.**<br>
Jalali, Gregorian and Hijri dates, official holidays, prayer times and the moment of Nowruz,
powered by [time.ir](https://www.time.ir). It greets you in every new terminal.

[![CI](https://github.com/Abolfazlrwm/tir/actions/workflows/ci.yml/badge.svg)](https://github.com/Abolfazlrwm/tir/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Abolfazlrwm/tir?color=8a63d2)](https://github.com/Abolfazlrwm/tir/releases/latest)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab)
![Platforms](https://img.shields.io/badge/platforms-Linux%20%7C%20macOS%20%7C%20Windows-0a7bbb)
![Dependencies](https://img.shields.io/badge/dependencies-none-2ea44f)
[![License](https://img.shields.io/badge/license-BSD--3--Clause-blue)](LICENSE)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Website](https://img.shields.io/badge/website-abolfazlrwm.github.io%2Ftir-7aa2f7)](https://abolfazlrwm.github.io/tir/)

[**Website**](https://abolfazlrwm.github.io/tir/) · [**راهنمای فارسی**](README.fa.md) · [Install](#install) · [Greeting](#a-greeting-in-every-terminal) · [Usage](#usage) · [Events](#your-events) · [Settings](#settings) · [Scripting](#scripting-and-status-bars) · [Changelog](CHANGELOG.md)

<img src="docs/demo.gif" alt="tir in a terminal: the greeting of a new terminal, today's dates and calendar, the holidays and the live dashboard" width="720">

</div>

## Features

- **A greeting in every new terminal**: `tir setup` adds two quiet lines to PowerShell, bash,
  zsh and fish, on Windows, Linux and macOS: today's three dates, the next azan, the next holiday,
  Nowruz and your events; Iftar and Sahar in Ramadan; the countdown to the Tahvil before Nowruz.
  It never waits for the network and takes a few milliseconds of Python.
- **Today at a glance**: the dates, this month with its official holidays, a year progress bar and
  countdowns to Nowruz, the next holiday and the next azan. `tir live` is a dashboard with a big clock
  and the phase of the moon.
- **A calendar to walk through**: `tir browse` (or `tir cal -i`) moves a day, a week or a month with
  the arrow keys, and shows each day's three dates, holidays, events, your events, prayer times and moon.
- **Persian that reads right**: holiday names, events and poems in Persian script, with their letters
  joined and written right to left even in terminals that cannot do it themselves, such as Windows
  Terminal; GNOME Terminal, Konsole and the Terminal of macOS get it as it is (`tir config persian`).
- **Fal-e Hafez**: `tir fal` opens the Divan at random: a ghazal from [ganjoor.net](https://ganjoor.net),
  couplet by couplet, in two columns. `tir config greeting_poem on` puts a couplet of the day in the greeting.
- **In Persian, if you like**: `tir config language fa` writes the greeting, the notifications,
  `tir agenda`, the prayer times and the holidays in Persian, right to left, with Persian digits.
- **Notifications at their time**: `tir notify install` notifies you at each azan (or minutes
  before it), of your events in the morning and of tomorrow's holiday in the evening, even with no
  terminal open: a tiny background program that starts at login, on Windows, macOS and Linux.
- **Your agenda**: `tir agenda` lists the holidays, Shab-e Yalda, Chaharshanbe Suri, the Tahvil,
  the start of Ramadan and your events of the coming weeks.
- **Any place**: the prayer times of 169 cities, or of any place by its coordinates:
  `tir config city Bajestan@34.52,58.18`.
- **Bring your calendar**: `tir events import calendar.ics` adds the events of Google Calendar,
  Outlook or a phone; `tir prompt` puts the date in the prompt of Starship, Oh My Posh or a shell.
- **Your events**: birthdays, anniversaries, rent days and appointments, once, every month or every
  year, on Jalali or Gregorian dates: `tir events add 1370/05/12 "Sara's birthday" --yearly`.
  The greeting and `tir` remind you of them, and `tir events --ics` exports them.
- **Nowruz to the minute**: `tir nowruz` tells the moment of Tahvil-e Sal, computed with an
  astronomical algorithm that matches the calendar for 424 years.
- **Countdowns and ages**: `tir until nowruz`, `tir until yalda`, `tir until 1406/01/01`, with the
  working days on the way; `tir age 1370/05/12`.
- **Official data from time.ir**: holidays (the lunar ones too), the official Hijri date of every
  day, the events of each day and the quote of the day. When time.ir is down, the calendar saved
  on an earlier day is used.
- **Any month, any year, any date**: `tir cal bahman`, `tir year`, `tir holidays --ics`,
  `tir convert 1405/12/29`, prayer times of 32 cities with `tir azan shiraz`.
- **Made for scripts**: `--json` and `--format` for status bars and prompts, with Persian digits.
- **Themes and Tab completion**: five color themes (`tir themes`: default, nord, dracula, gruvbox and
  mono), and commands, options, months, cities and settings that complete with Tab in PowerShell,
  bash, zsh and fish.
- **Up to date**: the greeting tells when a new version is out, and `tir update` installs it the way
  tir was installed: pip, pipx, `tir.pyz` or Scoop.
- **No dependencies**: Python 3.10+, or the Windows program of each release. Typed, linted and
  tested on Linux, macOS and Windows, with real shells.

<table>
<tr><th colspan="2">A new terminal (<code>tir greet</code>)</th></tr>
<tr><td colspan="2"><img src="docs/greet.svg" alt="the greeting of a new terminal: the dates, the next azan, the next holiday, Nowruz and an event" width="100%"></td></tr>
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
<tr><th><code>tir browse 1405/11/22</code></th><th><code>tir themes</code></th></tr>
<tr>
<td><img src="docs/browse.svg" alt="a calendar to walk through with the arrow keys, with the chosen day and its details" width="100%"></td>
<td><img src="docs/themes.svg" alt="the five color themes" width="100%"></td>
</tr>
<tr><th colspan="2"><code>tir fal</code></th></tr>
<tr><td colspan="2"><img src="docs/fal.svg" alt="a ghazal of Hafez in two columns, in Persian" width="100%"></td></tr>
<tr><th><code>tir agenda</code></th><th>A new terminal, with <code>tir config language fa</code></th></tr>
<tr>
<td><img src="docs/agenda.svg" alt="the coming holidays and events in one list" width="100%"></td>
<td><img src="docs/greet-fa.svg" alt="the greeting of a new terminal in Persian, right to left" width="100%"></td>
</tr>
</table>

## Install

**Linux and macOS** (Python 3.10 or later):

```sh
curl -fsSL https://abolfazlrwm.github.io/tir/install.sh | sh
```

**Windows**, in PowerShell (no Python needed):

```powershell
irm https://abolfazlrwm.github.io/tir/install.ps1 | iex
```

**Windows with [Scoop](https://scoop.sh)**:

```powershell
scoop bucket add tir https://github.com/Abolfazlrwm/tir
scoop install tir
tir setup
```

**macOS and Linux with [Homebrew](https://brew.sh)**:

```sh
brew tap abolfazlrwm/tir https://github.com/Abolfazlrwm/tir
brew install abolfazlrwm/tir/tir
tir setup
```

**Arch Linux**: the package is in [packaging/aur](packaging/aur) (`makepkg -si` there), and on
its way to the AUR as `tir`. **winget**: `Abolfazlrwm.tir` is [in review](https://github.com/microsoft/winget-pkgs/pull/525621).
See [packaging](packaging/README.md).

The install scripts install tir for your user only and then run `tir setup`, which shows the greeting in every
new terminal. The first one puts a single file in `~/.local/share/tir` and the `tir` command in
`~/.local/bin`; the second one puts tir in `%LOCALAPPDATA%\Programs\tir` and adds it to your `PATH`.
Read them first if you like: [install.sh](site/install.sh), [install.ps1](site/install.ps1).

**With Python**, on any system ([pipx](https://pipx.pypa.io) keeps it apart from your other packages):

```sh
pipx install git+https://github.com/Abolfazlrwm/tir
tir setup
```

`python -m pip install git+https://github.com/Abolfazlrwm/tir` works too, and without Git:
`python -m pip install https://github.com/Abolfazlrwm/tir/archive/refs/heads/main.zip`.
Each [release](https://github.com/Abolfazlrwm/tir/releases/latest) has `tir.pyz` (tir in one file,
for `python tir.pyz`), the Windows program as a zip and as one `.exe`, and a wheel.

To update tir: `tir update` (`scoop update tir` with Scoop). To remove it: `tir setup --remove`,
then delete the files above (`pipx uninstall tir` for pipx, `scoop uninstall tir` for Scoop).

## A greeting in every terminal

```console
$ tir setup
tir will greet you in every new terminal:

  ✓ Windows PowerShell   C:\Users\you\Documents\WindowsPowerShell\Microsoft.PowerShell_profile.ps1  (added)
```

`tir setup` finds the shells you use and adds a few marked lines (`# >>> tir >>>` to
`# <<< tir <<<`) to their startup files; `tir setup --remove` takes exactly those lines out again.

| Shell | Startup file |
| --- | --- |
| Windows PowerShell, PowerShell 7 | `$PROFILE` (on Windows, Linux and macOS) |
| bash | `~/.bashrc`; `~/.bash_profile` on macOS, whose terminals start login shells |
| zsh | `~/.zshrc` (`$ZDOTDIR/.zshrc`); above the instant prompt of Powerlevel10k, which allows no output after it |
| fish | a file of its own: `~/.config/fish/conf.d/tir.fish` (it replaces fish's greeting) |

- Name shells to choose them: `tir setup zsh fish`. `tir setup --status` shows where tir greets,
  and `tir setup --print bash` prints the lines to add by hand.
- In Persian: `tir config language fa`; Persian lines go from right to left, against the right
  edge of the terminal. A couplet of Hafez, a new one every day: `tir config greeting_poem on`.
- `tir setup` installs the Tab completion of each shell too: `tir cal ba<Tab>` gives `bahman`,
  `tir config theme <Tab>` the themes. In zsh it needs the completion system (`compinit`), which
  oh-my-zsh, Prezto and most setups load. `tir completion bash` prints the script by itself.
- The lines run `tir greet` only in interactive shells whose output is a terminal, so scripts,
  `ssh host command`, `scp` and `rsync` are not affected. Files keep their encoding and line endings.
- In PowerShell the greeting comes with the first prompt, once the profiles have loaded, so
  PowerShell does not report a slow profile. Keep tir's lines after the ones that set your prompt
  (oh-my-posh, starship), as `tir setup` does.
- `tir greet` never waits for the network. The facts of the day are worked out once and saved, and
  the next terminals only add the countdowns: a new terminal waits about as long as Python takes to
  start. When the saved calendar of time.ir is a week old, it is refreshed in the background.
- One line instead of two: `tir config greeting short`. Only in the first terminal of the day:
  `tir config greeting_once on`. Your events of the next days: `tir config reminders 7`.
- cmd.exe has no startup file for this; use PowerShell or Windows Terminal.

## Usage

| Command | Shows |
| --- | --- |
| `tir` | today: the dates, this month, the year progress, the next holiday and azan, your events |
| `tir greet [CITY]` | two short lines for a new terminal (`-1` for one line) |
| `tir setup [SHELL...]` | the greeting in every new terminal (`--remove`, `--status`, `--print`) |
| `tir cal [MONTH] [YEAR]` | a month: `tir cal 11`, `tir cal bahman`, `tir cal 1 1406` (`-e` lists its events, `-i` to walk through) |
| `tir browse [DATE]` | a calendar to walk through: arrows, PgUp and PgDn, T for today, Q to quit |
| `tir year [YEAR]` | the twelve months of a year |
| `tir holidays [YEAR]` | the official holidays, with a countdown (`--fa` Persian titles, `--ics FILE` a calendar file) |
| `tir convert DATE` | a date in the three calendars: `1405/10/10`, `2026-12-31`, `today`, `tomorrow`, `+N` |
| `tir azan [CITY]` | the prayer times of a city (`--list` for the cities, `-d` for another day) |
| `tir live [CITY]` | a live dashboard: a big clock and countdowns, updated every second (Ctrl+C quits) |
| `tir events` | your events (`add`, `remove`, `--path`, `--ics FILE`) |
| `tir until TARGET` | days, weeks and working days until a date, `nowruz`, `yalda`, `chaharshanbe suri` or an event |
| `tir age BIRTHDAY` | an age in years, months and days, and the next birthday |
| `tir nowruz [YEAR]` | the moment of Tahvil-e Sal, in Tehran time and UTC, and the countdown to it |
| `tir config [KEY] [VALUE]` | the settings (`--unset`, `--path`) |
| `tir doctor` | what tir sees: its files, settings, shells and whether time.ir answers |
| `tir agenda [DAYS]` | the holidays, special days and your events of the next 30 days (`-a` with every occasion) |
| `tir notify [ACTION]` | notifications at each azan, for your events and holidays: `install`, `remove`, `test` |
| `tir prompt [FORMAT]` | today's date for the prompt of a shell (`--print starship` and others: the lines to add) |
| `tir events import FILE` | the events of a calendar file (.ics) or address, e.g. from Google Calendar |
| `tir fal` | a fal of Hafez: a ghazal at random from ganjoor.net (needs the internet) |
| `tir themes` | the color themes; choose one with `tir config theme NAME` |
| `tir completion SHELL` | the Tab completion of `powershell`, `bash`, `zsh` or `fish` (`tir setup` installs it) |
| `tir update` | installs the latest version, the way tir was installed (`--check` only tells) |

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
Without colors, `[10]` marks today and `*16*` an official holiday.

```console
$ tir nowruz
Nowruz 1406
Tahvil-e Sal  Shanbeh 29 Esfand 1405, 23:55 Tehran time  ·  20 March 2027, 20:25 UTC
1 Farvardin   1-Shanbeh 1 Farvardin 1406  ·  Sunday 21 March 2027
Countdown     in 78 days 7 hours 41 minutes
$ tir until 1405/11/22
Date          4-Shanbeh 22 Bahman 1405  ·  Wednesday 10 February 2027
When          in 40 days  ·  5 weeks and 5 days
Working days  31 (without Fridays and official holidays)
```

## Your events

```sh
tir events add 1405/11/03 "Dentist at 16:30"            # once, on a Jalali date
tir events add 2027-02-14 "Flight to Rome"              # once, on a Gregorian date
tir events add 1370/05/12 "Sara's birthday" --yearly    # every year; her age is shown
tir events add 1 Rent --monthly                         # the 1st of every Jalali month
tir events add 12/25 Christmas --yearly --gregorian     # every 25 December
tir events                                              # the list, by date, with numbers
tir events remove 2                                     # or: tir events remove dentist
tir until sara                                          # how long until an event
```

They are kept in a text file that you can edit too (`tir events --path`), one event per line:

```text
1405/11/03 Dentist at 16:30
yearly 1370/05/12 Sara's birthday
monthly 1 Rent
yearly g:12/25 Christmas
```

The 31st of a month falls on its last day, and 30 Esfand on 29 Esfand in common years.
`tir events --ics events.ics` writes the next two years of your events for any calendar app.

## Settings

`tir config` shows the settings and where they come from; `tir config KEY VALUE` changes one,
`tir config KEY --unset` restores its default.

| Setting | Default | Effect |
| --- | --- | --- |
| `city` | `tehran` | the city of the prayer times: `tir config city gonabad` (Persian names work too) |
| `style` | `modern` | the look of the calendar: `modern`, `classic` or `compact` |
| `notifications` | `on` | the desktop notifications of `tir` (the quote and coming holidays) |
| `greeting` | `full` | two lines (`full`) or one (`short`) in a new terminal |
| `greeting_once` | `off` | greet in the first terminal of the day only |
| `reminders` | `7` | how many days ahead your events are shown (0-60) |
| `theme` | `default` | the colors: `default`, `nord`, `dracula`, `gruvbox` or `mono` (see `tir themes`) |
| `persian` | `auto` | Persian text: `visual` (tir joins the letters and writes them right to left), `logical` (the terminal does it) or `auto` |
| `update_check` | `on` | look for a new version once a week, when the calendar is refreshed in the background |
| `language` | `en` | `fa`: the greeting, the notifications, `tir agenda`, the prayer times and the holidays in Persian |
| `greeting_poem` | `off` | a couplet of Hafez in the greeting, a new one every day (downloaded in the background) |
| `notify_azan` | `on` | `tir notify`: a notification at each azan |
| `notify_before` | `0` | `tir notify`: how many minutes before each azan (0-60) |
| `notify_events` | `on` | `tir notify`: your events at 9:00, and tomorrow's holiday at 20:00 |

The file is `%APPDATA%\tir\config.ini` on Windows and `~/.config/tir/config.ini` elsewhere.

| Environment variable | Effect |
| --- | --- |
| `TIR_CITY` | a city that comes before the `city` setting |
| `TIR_PERSIAN` | `visual` or `logical`, before the `persian` setting |
| `TIR_CACHE_DIR`, `TIR_CONFIG_DIR` | other folders for the cache and for the settings and events |
| `NO_COLOR`, `FORCE_COLOR` | no colors, or colors even when the output is not a terminal |

## Notifications

```console
$ tir notify install
tir will notify you at each azan, of your events and of tomorrow's holidays,
from every login on (HKCU\Software\Microsoft\Windows\CurrentVersion\Run (tir notifications)). It runs now too.
```

`tir notify install` starts a small program, `tir notify watch`, right away and at every login:
from the registry on Windows (without a window: `pythonw` or the `tirw.exe` of the Windows build),
a launch agent on macOS and an autostart entry on Linux desktops. It sleeps until the next azan,
shows a notification, and never waits for the network. `tir notify` shows what is still to come
today, `tir notify test` shows a notification now, and `tir notify remove` stops it for good.
With `tir config notify_before 10`, the azan comes 10 minutes early; with `tir config language fa`,
in Persian.

## The date in your prompt

`tir prompt` prints today's date, `12 Dey` (or `۱۲ دی` in Persian), from the facts saved for the
day: a few milliseconds of Python, never the network. Any field of `--format` works, with the time
and the next azan: `tir prompt "{weekday} {jd} {jmonth} · {azan} {azan_time}"`.
`tir prompt --print TOOL` prints the lines to add for `starship`, `oh-my-posh`, `powershell`,
`bash`, `zsh` or `fish`; for Starship:

```toml
[custom.tir]
command = "tir prompt"
when = true
format = "[$output]($style) "
style = "bold cyan"
```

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
| `{azan}`, `{azan_fa}`, `{azan_time}`, `{azan_in}`, `{city}` | the next azan of your city: `Azan-e Zohr`, `اذان ظهر`, `11:39`, `4h 40m`, `Gonabad` |

`--json` has the next holiday, the next azan and your coming events too. The data is cached for
the day, so these calls are instant after the first one. A few ideas:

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

## How it works

- **time.ir** is a Next.js site. tir reads the JSON that its pages embed (the home page, the
  yearly calendar and the prayer times), not their HTML, whose class names change with every
  deployment. Each page is downloaded at most once a day and kept in `~/.cache/tir` on Linux,
  `~/Library/Caches/tir` on macOS and `%LOCALAPPDATA%\tir` on Windows.
- **When time.ir is down**, tir uses this year's calendar as it was saved on an earlier day, with
  its holidays and Hijri dates. Without any, it computes the Jalali calendar itself (`-o` asks for
  that): exact from 1210 to 1633 (1831 to 2255), with Fridays and the fixed solar holidays only,
  as lunar holidays depend on the moon.
- **Prayer times** of Tehran are the official ones of time.ir. Other cities are computed with
  the method of the Institute of Geophysics of the University of Tehran (Fajr 17.7°, Maghrib
  4.5°); for Tehran, the computed times are within a minute of time.ir's.
- **Tahvil-e Sal** is the March equinox, found with the method of Jean Meeus (Astronomical
  Algorithms, chapter 27). It is within 40 seconds of the moments announced by the University of
  Tehran for 1399 to 1409, so tir shows it to the minute, and with the rule "before noon in Tehran,
  Nowruz is that day" it gives the same Nowruz as the calendar for every year from 1210 to 1633.
- **The greeting** saves the facts of the day with `marshal` and reads them back without loading
  the rest of tir; they are worked out again when the day, the settings, the events or the cache change.
- **Notifications** use `notify-send` on Linux and BSD (`sudo apt install libnotify-bin`),
  `osascript` on macOS and Windows PowerShell toasts on Windows 10 and 11.
- **Persian text** (holidays and events, `-e`, `--fa`, `tir fal`) is written in one of two ways.
  Terminals that handle right-to-left text themselves (GNOME Terminal and the other VTE terminals,
  Konsole, the Terminal of macOS) get it as it is. In the others, such as Windows Terminal, tir
  joins the letters itself with the presentation forms of Unicode and writes each line right to
  left, with numbers and Latin words left to right, and without the short vowels, which these
  terminals cannot place. `tir config persian` overrides the choice. Everything else is in Latin
  letters and works everywhere.
- **The fal** comes from the API of [ganjoor.net](https://ganjoor.net), which picks a ghazal of
  Hafez at random. **The moon** follows its mean motion, within about half a day of the true phases.
- **Updates**: once a week, when the calendar is refreshed in the background, tir asks GitHub for
  its latest release (`tir config update_check off` stops it). Nothing is installed without `tir update`.
- **Cities**: the 31 capitals and Gonabad have the coordinates of GeoNames; the other cities, those
  of [Wikidata](https://www.wikidata.org). A place given by its coordinates gets the computed times
  in Iran's time.
- **Calendar files**: `tir events import` keeps single events from today on (with their time, in
  Iran's time) and yearly ones on their Gregorian day; events that repeat monthly, weekly or daily
  cannot be repeated by tir, so they are left out and counted.

## Development

```sh
git clone https://github.com/Abolfazlrwm/tir && cd tir
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
python -m unittest discover -s tests -v            # no network needed
ruff check . && ruff format --check . && mypy
python scripts/screenshots.py                      # redraws docs/*.svg
python scripts/build_pyz.py dist/tir.pyz           # tir in one file
```

See [CONTRIBUTING.md](CONTRIBUTING.md). Releases are built by GitHub Actions when a `v*` tag is
pushed, which also updates the Scoop manifest (`bucket/tir.json`), and the
[website](https://abolfazlrwm.github.io/tir/) (`site/`, with the install scripts) is published to
GitHub Pages on every change.

## Credits and license

- tir was written by [Pouriya Jahanbakhsh](https://github.com/pouriya/tir) (2017–2020); this
  project continues it, with its history.
- Dates, holidays, events, quotes and the prayer times of Tehran come from
  [time.ir](https://www.time.ir). This project is not affiliated with time.ir.
- BSD 3-Clause license, see [LICENSE](LICENSE).
