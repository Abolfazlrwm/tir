# Changelog

All notable changes to this project are written here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are dates (`YY.MM.DD`), as in
the original tir.

## [Unreleased]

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

[Unreleased]: https://github.com/Abolfazlrwm/tir/compare/v27.01.01...HEAD
[27.01.01]: https://github.com/Abolfazlrwm/tir/compare/v26.12.31...v27.01.01
[26.12.31]: https://github.com/Abolfazlrwm/tir/compare/20.07.26...v26.12.31
[20.07.26]: https://github.com/Abolfazlrwm/tir/compare/19.10.07...20.07.26
[19.10.07]: https://github.com/Abolfazlrwm/tir/compare/19.5.12...19.10.07
[19.5.12]: https://github.com/Abolfazlrwm/tir/releases/tag/19.5.12
