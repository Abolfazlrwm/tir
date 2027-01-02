# Changelog

All notable changes to this project are written here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are dates (`YY.MM.DD`), as in
the original tir.

## [Unreleased]

## [27.01.02.3] - 2027-01-02

### Added

- `tir browse`, also `tir cal -i`: a calendar to walk through with the arrow keys (a day, a week or
  a month at a time; T for today, Q to quit), with each day's three dates, holidays, events, your
  events, prayer times and the phase of the moon.
- `tir fal`: a fal of Hafez, a ghazal at random from ganjoor.net, couplet by couplet in two columns.
- Persian text reads right in every terminal: where the terminal cannot join the letters and write
  right to left, as in Windows Terminal, tir does it for holiday names, events and poems; GNOME
  Terminal, Konsole and the Terminal of macOS get the text as it is. The setting `persian` (`auto`,
  `visual` or `logical`) and `TIR_PERSIAN` choose.
- Themes: `tir themes` shows them and `tir config theme nord` chooses one (`default`, `nord`,
  `dracula`, `gruvbox`, or `mono` without colors).
- Tab completion for PowerShell, bash, zsh and fish, installed by `tir setup` (run it again to get
  it); `tir completion SHELL` prints the script.
- `tir update`: installs the latest version the way tir was installed (pip, pipx or `tir.pyz`; with
  Scoop and the Windows program, it tells what to run). Once a week, with the background refresh of
  the calendar, tir looks for a new version, and the greeting tells when one is out
  (`tir config update_check off` stops it). `tir doctor` shows the latest version.
- A Scoop bucket: `scoop bucket add tir https://github.com/Abolfazlrwm/tir`, then `scoop install tir`.
- The live dashboard shows the phase of the moon.

### Changed

- The lines that `tir setup` adds to bash and zsh also load the Tab completion in interactive
  shells; run `tir setup` again to update them.
- When its output is not a terminal, tir takes its width from `COLUMNS`.

## [27.01.02.2] - 2027-01-02

### Changed

- In PowerShell, the greeting comes with the first prompt, once the profiles have loaded, so
  PowerShell no longer reports a slow profile ("Loading personal and system profiles took ...").
  Run `tir setup` again to update your profile.

## [27.01.02.1] - 2027-01-02

### Changed

- On Windows, a new terminal runs the greeting with Python directly instead of the `tir` launcher
  of pip, in about half the time; when that Python is gone, it falls back to the `tir` command.
  Run `tir setup` again to update your profile.
- A folder named `tir` in the folder of a terminal can no longer stand in for the installed tir
  when the greeting runs.

## [27.01.02] - 2027-01-02

tir greets you in every new terminal, on Windows, Linux and macOS.

### Added

- `tir greet`: two short lines for a new terminal, with today's dates, the next azan, the next
  holiday, Nowruz and your coming events; Iftar and Sahar in Ramadan, the countdown to the Tahvil
  in the month before Nowruz, Shab-e Yalda and Chaharshanbe Suri. It never waits for the network:
  the facts of the day are saved once and the next terminals only add the countdowns.
- `tir setup`: the greeting in every new terminal, for Windows PowerShell, PowerShell 7, bash, zsh
  (Powerlevel10k included) and fish; `--remove` takes its lines out again, `--status` and `--print`
  show them. Startup files keep their encoding and line endings.
- Install scripts: `curl -fsSL https://abolfazlrwm.github.io/tir/install.sh | sh` on Linux and
  macOS, `irm https://abolfazlrwm.github.io/tir/install.ps1 | iex` on Windows. Both run `tir setup`.
- `tir events`: your birthdays, anniversaries, rent days and appointments, once, monthly or yearly,
  on Jalali or Gregorian dates, in a text file you can edit. `tir` and the greeting remind you of
  them, `--json` has them, and `tir events --ics` exports them.
- `tir nowruz`: the moment of Tahvil-e Sal in Tehran time and UTC, computed with the method of
  Meeus, and the countdown to it.
- `tir until`: days, weeks and working days until a date, Nowruz, Shab-e Yalda, Chaharshanbe Suri
  or one of your events. `tir age`: an age in the Jalali calendar and the next birthday.
- `tir config`: settings that stay (city, style, notifications, greeting, reminders).
- `tir doctor`: the version, files, settings, shells and whether time.ir answers.
- The live dashboard counts down to the Tahvil before Nowruz and shows your events of the day.
- Release files: `tir.pyz` (tir in one file for Python 3.10+) and `tir-windows-x64.zip` (the
  Windows program, quick to start), next to `tir-windows-x64.exe`.

### Changed

- When time.ir cannot be reached, tir uses this year's calendar as saved on an earlier day, with
  its holidays and Hijri dates, instead of the offline calendar.
- tir starts faster: the network modules of Python are loaded only when a page is downloaded.
- `TIR_CITY` still works, and comes before the new `city` setting.

## [27.01.01.1] - 2027-01-01

### Added

- `tir live`: a dashboard that updates every second, with a big clock, today's dates, the month
  and countdowns to the next azan, the next holiday and Nowruz.
- The next azan of your city (`TIR_CITY`) in the default view, in `--json` and in `--format`
  (`{azan}`, `{azan_fa}`, `{azan_time}`, `{azan_in}`, `{city}`).
- `tir holidays --ics [FILE]`: the official holidays as an iCalendar file for Google Calendar,
  Outlook or a phone.
- A standalone Windows executable in every release, for computers without Python.

### Changed

- For Tehran, every command uses the official prayer times of time.ir.
- A wrong `TIR_CITY` no longer stops `tir`: it warns and shows the times of Tehran.

## [27.01.01] - 2027-01-01

### Added

- Gonabad in the cities of `tir azan`; its computed times agree with published timetables.
- A website on GitHub Pages: https://abolfazlrwm.github.io/tir/
- An animated demo in the README and a social preview image, both drawn from the real output of tir.

## [26.12.31] - 2026-12-31

A new tir for the new time.ir, with many new features.

### Added

- Commands: `tir cal` (any month), `tir year` (the twelve months), `tir holidays` (official
  holidays with a countdown), `tir convert` (Jalali and Gregorian dates, both ways) and
  `tir azan` (prayer times of the 31 province capitals).
- A modern calendar drawn with Unicode boxes, with the Jalali, Hijri and Gregorian day of each
  day; `--style classic` keeps the look of the original tir and `--style compact` is small.
  Without Unicode support the calendar is drawn with ASCII characters (`--ascii` forces it).
- The year progress, a countdown to Nowruz and the next official holiday in the default view
  (`-i` hides them), and the Hijri date line (`-l` hides it).
- The official Hijri date of every day of the current year, from the yearly calendar of time.ir.
- English names for the official holidays, and their Persian titles with `--fa`.
- `--json`, `--format` and `--persian-digits` for scripts and status bars.
- Today's events (`-e`) and the events of a month (`tir cal -e`).
- Windows and macOS support: colors, desktop notifications and the cache folder.
- An offline Jalali calendar, used when time.ir cannot be reached (`-o` asks for it).
- A small Python API: `tir.from_gregorian`, `tir.to_gregorian`, `tir.is_leap`, `tir.nowruz`.
- Type hints, about a hundred unit tests, and GitHub Actions for tests on Linux, macOS and
  Windows, linting, type checking and releases.

### Changed

- tir reads the JSON embedded in the pages of time.ir, which was rebuilt with Next.js, instead
  of their HTML class names. The quote of the day is cleaned of HTML.
- tir is installed with pip or pipx as a `tir` command, needs Python 3.10 or newer, and has no
  dependencies: `requests` and `lxml` are no longer needed.
- The cache keeps the data of each page for the day, in the cache folder of each system.

### Fixed

- A crash when `~/.cache` did not exist.
- Spring was shown in red instead of green.
- Normal days were invisible on terminals with a light background.

### Removed

- `setup.py`, `Makefile` and `bin/crawler.py`.

## [20.07.26] - 2020-07-26

### Fixed

- Detect the new name of Mordad in the page of time.ir.

## [19.10.07] - 2019-10-07

### Added

- Keep today's page of time.ir in a cache; `-u` updates it.

## [19.5.12] - 2019-05-12

### Fixed

- Get rid of the 'topWrapper' tag.

### Changed

- The format of the month names.

[Unreleased]: https://github.com/Abolfazlrwm/tir/compare/v27.01.02.3...HEAD
[27.01.02.3]: https://github.com/Abolfazlrwm/tir/compare/v27.01.02.2...v27.01.02.3
[27.01.02.2]: https://github.com/Abolfazlrwm/tir/compare/v27.01.02.1...v27.01.02.2
[27.01.02.1]: https://github.com/Abolfazlrwm/tir/compare/v27.01.02...v27.01.02.1
[27.01.02]: https://github.com/Abolfazlrwm/tir/compare/v27.01.01.1...v27.01.02
[27.01.01.1]: https://github.com/Abolfazlrwm/tir/compare/v27.01.01...v27.01.01.1
[27.01.01]: https://github.com/Abolfazlrwm/tir/compare/v26.12.31...v27.01.01
[26.12.31]: https://github.com/Abolfazlrwm/tir/compare/20.07.26...v26.12.31
[20.07.26]: https://github.com/Abolfazlrwm/tir/compare/19.10.07...20.07.26
[19.10.07]: https://github.com/Abolfazlrwm/tir/compare/19.5.12...19.10.07
[19.5.12]: https://github.com/Abolfazlrwm/tir/releases/tag/19.5.12
