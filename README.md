# `tir`
Have [**time.ir**](https://www.time.ir) in your terminal: today's Jalali (solar), Gregorian and
Hijri (lunar) dates, this month's calendar with its holidays, today's events, and the quote of
the day as a desktop notification.

[![tests](https://github.com/Abolfazlrwm/tir/actions/workflows/tests.yml/badge.svg)](https://github.com/Abolfazlrwm/tir/actions/workflows/tests.yml)

> Based on [pouriya/tir](https://github.com/pouriya/tir) by Pouriya Jahanbakhsh, which stopped
> working when time.ir was redesigned. This version reads the new time.ir, runs on **Linux, macOS
> and Windows**, needs no third-party packages, and shows a locally computed calendar when
> time.ir cannot be reached.

```text
$ tir
Emruz:  5-Shanbeh  10      Dey(10) 1405  Zemestan
Today:  Thursday   31 December(12) 2026  Winter
Qamari: 5-Shanbeh  21    Rajab(07) 1448
System time: 16:32:37

  Dey 1405  |  December 2026 - January 2027  |  Rajab - Sha'ban 1448
 ________  ________  ________  ________  ________  ________  ________
| Shanbe ||  Yek   ||   Do   ||   Se   || Chahar ||  Panj  || Jom'eh |
 ________  ________  ________  ________  ________  ________  ________
|        ||        ||        ||        ||        ||        ||        |
|   28   ||   29   ||   30   ||   01   ||  *02*  ||   03   ||   04   |
| 09  19 || 10  20 || 11  21 || 12  22 || 13  23 || 14  24 || 15  25 |
|________||________||________||________||________||________||________|
 ________  ________  ________  ________  ________  ________  ________
|        ||        ||        ||        ||        ||        ||        |
|   05   ||   06   ||   07   ||   08   ||   09   ||  [10]  ||   11   |
| 16  26 || 17  27 || 18  28 || 19  29 || 20  30 || 21  31 || 22  01 |
|________||________||________||________||________||________||________|
 ________  ________  ________  ________  ________  ________  ________
|        ||        ||        ||        ||        ||        ||        |
|   12   ||   13   ||   14   ||   15   ||  *16*  ||   17   ||   18   |
| 23  02 || 24  03 || 25  04 || 26  05 || 27  06 || 28  07 || 29  08 |
|________||________||________||________||________||________||________|
 ________  ________  ________  ________  ________  ________  ________
|        ||        ||        ||        ||        ||        ||        |
|   19   ||   20   ||   21   ||   22   ||   23   ||   24   ||   25   |
| 30  09 || 01  10 || 02  11 || 03  12 || 04  13 || 05  14 || 06  15 |
|________||________||________||________||________||________||________|
 ________  ________  ________  ________  ________  ________  ________
|        ||        ||        ||        ||        ||        ||        |
|   26   ||   27   ||   28   ||   29   ||   30   ||   01   ||   02   |
| 07  16 || 08  17 || 09  18 || 10  19 || 11  20 || 12  21 || 13  22 |
|________||________||________||________||________||________||________|

Powered by https://www.time.ir
```
Each day shows its Jalali day, and under it its Hijri and Gregorian days. In a terminal, today is
green and holidays (Fridays included) are red. Without colors (`-C`), `[10]` marks today and
`*16*` an official holiday.

## راهنمای فارسی
`tir` تاریخ امروز (شمسی، میلادی و قمری)، تقویم ماه جاری با تعطیلات، مناسبت‌های امروز و سخن روز
را از [time.ir](https://www.time.ir) می‌گیرد و در ترمینال نشان می‌دهد.

این نسخه بر پایهٔ پروژهٔ [pouriya/tir](https://github.com/pouriya/tir) است که بعد از طراحی جدید
time.ir از کار افتاده بود. تغییرات اصلی:

* سازگار با سایت جدید time.ir
* اجرا روی لینوکس، مک و **ویندوز** (رنگ‌ها و اعلان‌ها در هر سه)
* بدون نیاز به کتابخانهٔ جانبی (`requests` و `lxml` دیگر لازم نیستند)
* اگر اینترنت یا time.ir در دسترس نباشد، تقویم شمسی روی همین سیستم محاسبه و نمایش داده می‌شود
* نمایش تاریخ قمری، نام ماه‌ها بالای تقویم و مناسبت‌های امروز (`-e`)

نصب (پایتون ۳٫۹ به بالا):
```sh
pipx install git+https://github.com/Abolfazlrwm/tir
```
یا بدون Git:
```sh
python -m pip install https://github.com/Abolfazlrwm/tir/archive/refs/heads/master.zip
```
اجرا: `tir` — بدون اعلان دسکتاپ: `tir -q -H` — فهرست گزینه‌ها: `tir -h`

## Installation
You need **Python 3.9** or newer; nothing else.

With [pipx](https://pipx.pypa.io) (recommended on every system):
```sh
pipx install git+https://github.com/Abolfazlrwm/tir
```
With pip, without Git (on Windows, `py` can be used instead of `python`):
```sh
python -m pip install https://github.com/Abolfazlrwm/tir/archive/refs/heads/master.zip
```
From a clone:
```sh
git clone https://github.com/Abolfazlrwm/tir
cd tir
python -m pip install .
```
You can also run it from the cloned folder without installing: `python -m tir`.  
If the `tir` command is not found after a pip install, the Scripts (or bin) folder of Python is
not on your `PATH`; `python -m tir` always works.

To uninstall: `pipx uninstall tir` or `python -m pip uninstall tir`.

## Options
```text
usage: tir [-h] [-s] [-g] [-l] [-c] [-t] [-C] [-q] [-H] [-e] [-o] [-u] [-a] [-V]

options:
  -h, --help          show this help message and exit
  -s, --solar         do not show the solar (Jalali) date
  -g, --gregorian     do not show the Gregorian date
  -l, --lunar         do not show the lunar Hijri (Qamari) date
  -c, --calendar      do not show the calendar
  -t, --time          do not show the time
  -C, --color         do not use colors
  -q, --quote         do not show the quote of the day as a notification
  -H, --holidays      do not notify when tomorrow or the day after is a holiday
  -e, --events        show today's events and occasions
  -o, --offline       do not connect to time.ir; compute the calendar locally
  -u, --update-cache  download today's data again even if it is cached
  -a, --about         show the program's description and exit
  -V, --version       show program's version number and exit
```
So for example `tir -g -l -c -t -q -H` shows:
```text
Emruz: 5-Shanbeh  10 Dey(10) 1405  Zemestan

Powered by https://www.time.ir
```
The options of the original `tir` still work the same way; `-l`, `-e`, `-o` and `-V` are new.

## Good to know
* **Once a day:** time.ir is visited at most once a day. Today's data is kept in
  `~/.cache/tir/` on Linux and BSD (`$XDG_CACHE_HOME/tir/` if set), `~/Library/Caches/tir/` on
  macOS and `%LOCALAPPDATA%\tir\` on Windows. `TIR_CACHE_DIR` chooses another folder and `tir -u`
  downloads again.
* **Offline calendar:** when time.ir cannot be reached or its page has changed, `tir` prints a
  warning and shows a calendar computed on your computer (`-o` does that on purpose). Its Jalali
  dates are exact for the years 1210 to 1633 (1831 to 2255), but it has no Hijri dates and marks
  only Fridays and the fixed solar holidays (1-4, 12 and 13 Farvardin, 14 and 15 Khordad,
  22 Bahman, 29 Esfand): lunar holidays depend on official announcements.
* **Notifications** use `notify-send` on Linux and BSD (`sudo apt install libnotify-bin` on
  Debian and Ubuntu), `osascript` on macOS and Windows PowerShell toasts on Windows 10 and 11.
  `-q -H` turns them off.
* **Colors** are used only when the output is a terminal. `-C` or the `NO_COLOR` environment
  variable turns them off; `FORCE_COLOR` forces them. To change them, edit `THEME` in
  [`tir/render.py`](tir/render.py).
* **Persian text** (`-e`) needs a terminal that supports right-to-left text, such as GNOME
  Terminal or Konsole. Terminals without it show Persian words with their letters reversed.

## Development
```sh
python -m unittest discover -s tests -v
```
The tests need no network. See [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Credits and license
* Original program: [pouriya/tir](https://github.com/pouriya/tir) by Pouriya Jahanbakhsh.
* Dates, holidays, events and quotes come from [time.ir](https://www.time.ir); this project is
  not affiliated with time.ir.
* BSD 3-Clause license, see [`LICENSE`](LICENSE).
