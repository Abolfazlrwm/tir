"""``tir browse``: a calendar to walk through with the arrow keys.

Each day shows its three dates, its holidays and events, your events, the prayer times of your
city and the moon. Left and right move a day, up and down a week, Page Up and Page Down (or
[ and ]) a month, T goes back to today and Q or Esc quits.
"""

from __future__ import annotations

import contextlib
import datetime
import os
import sys
from collections.abc import Callable, Iterator, Sequence
from typing import TextIO

from . import astro, holidays, jalali, prayer, render
from .data import Data
from .events import Reminder
from .model import HIJRI_MONTHS
from .style import Painter, enable_windows_ansi

HELP = "\u2190\u2192 day  \u2191\u2193 week  PgUp PgDn month  T today  Q quit"
HELP_ASCII = "arrows: day and week  PgUp PgDn: month  T: today  Q: quit"
WINDOWS_KEYS = {"K": "left", "M": "right", "H": "up", "P": "down", "I": "pageup", "Q": "pagedown", "G": "home"}
ESCAPE_KEYS = {
    "[D": "left",
    "[C": "right",
    "[A": "up",
    "[B": "down",
    "OD": "left",
    "OC": "right",
    "OA": "up",
    "OB": "down",
    "[5~": "pageup",
    "[6~": "pagedown",
    "[H": "home",
    "[1~": "home",
    "OH": "home",
}
CHARACTER_KEYS = {
    "q": "quit",
    "Q": "quit",
    "\x1b": "quit",
    "\x03": "quit",
    "t": "home",
    "T": "home",
    "h": "left",
    "l": "right",
    "k": "up",
    "j": "down",
    "[": "pageup",
    "]": "pagedown",
    "p": "pageup",
    "n": "pagedown",
}
STEPS = {"left": -1, "right": 1, "up": -7, "down": 7}


def move(date: datetime.date, key: str, today: datetime.date) -> datetime.date:
    """The day chosen after a key; the same day when the key means nothing."""
    if key in STEPS:
        moved = date + datetime.timedelta(days=STEPS[key])
    elif key in ("pageup", "pagedown"):
        year, month, day = jalali.from_gregorian(date)
        month += 1 if key == "pagedown" else -1
        if month > 12:
            year, month = year + 1, 1
        elif month < 1:
            year, month = year - 1, 12
        if not jalali.MIN_YEAR <= year <= jalali.MAX_YEAR:
            return date
        moved = jalali.to_gregorian(year, month, min(day, jalali.month_length(year, month)))
    elif key == "home":
        return today
    else:
        return date
    try:
        jalali.from_gregorian(moved)
    except ValueError:  # outside the calendar of tir
        return date
    return moved


def frame(
    data: Data,
    date: datetime.date,
    city: prayer.City,
    paint: Painter,
    reminders: Sequence[Reminder] = (),
) -> list[str]:
    """The month of the chosen day, and what that day holds."""
    year, month, day = jalali.from_gregorian(date)
    calendar_year = data.year(year)
    calendar = calendar_year.month(month)
    lines = render.modern_calendar(calendar, paint, selected=day)
    if not paint.colored:
        lines = [*lines[:-1], "[10] = today, *10* = official holiday, >10< = the chosen day"]
    dot = f"  {paint.glyph('dot')}  "

    dates = [paint(render.solar_text(date), "month_name"), paint(render.gregorian_text(date), "weekday")]
    hijri = calendar_year.hijri_date(month, day)
    if hijri is not None:
        dates.append(f"{hijri[2]} {HIJRI_MONTHS[hijri[1] - 1]} {hijri[0]}")
    rows = [("", dot.join(dates))]
    cell = calendar.day(day)
    titles = [event.title for event in calendar.events_on(day)]
    if cell is not None and cell.is_holiday:
        holiday = holidays.Holiday(
            year, month, day, [event.title for event in calendar.events_on(day) if event.is_holiday]
        )
        rows.append(("Holiday", paint(paint.fa(holiday.label()), "holiday")))
    for title in titles[:4]:
        rows.append(("Events" if title == titles[0] else "", paint.fa(title)))
    yours = [reminder.label(date) for reminder in reminders if next(reminder.dates(date, date), None)]
    if yours:
        rows.append(("Yours", paint(paint.fa(", ".join(yours)), "accent")))
    times = data.prayer_times(city, date)
    azans = "  ".join(f"{prayer.label(key)} {paint(times.times[key], 'time')}" for key in prayer.AZANS)
    rows.append(("Azan", f"{azans}  {paint('(' + city.name + ')', 'note')}"))
    phase, lit, _ = astro.moon(datetime.datetime.combine(date, datetime.time(21)))
    rows.append(("Moon", f"{phase}, {round(lit * 100)}% lit"))
    rows.append(("When", paint(render.relative_days((date - data.today).days), "accent")))
    lines.append("")
    lines += ["  " + paint(label.ljust(8), "label") + value if label or value else "" for label, value in rows]
    lines += ["", paint("  " + (HELP if paint.unicode else HELP_ASCII), "note")]
    return lines


def decode(sequence: str) -> str:
    """The key of an escape sequence (after ESC): "left", "pageup", ... or "quit" for ESC alone."""
    if not sequence:
        return "quit"
    return ESCAPE_KEYS.get(sequence, "")


@contextlib.contextmanager
def keyboard() -> Iterator[Callable[[], str]]:
    """Reads one key at a time, without waiting for Enter."""
    if sys.platform == "win32":
        import msvcrt

        def read_windows() -> str:
            character = msvcrt.getwch()
            if character in ("\x00", "\xe0"):
                return WINDOWS_KEYS.get(msvcrt.getwch(), "")
            return CHARACTER_KEYS.get(character, "")

        yield read_windows
    else:
        import select
        import termios
        import tty

        descriptor = sys.stdin.fileno()
        saved = termios.tcgetattr(descriptor)
        try:
            tty.setcbreak(descriptor)

            def read_posix() -> str:
                character = os.read(descriptor, 1).decode(errors="ignore")
                if character != "\x1b":
                    return CHARACTER_KEYS.get(character, "")
                sequence = ""
                while select.select([descriptor], [], [], 0.05)[0]:
                    sequence += os.read(descriptor, 1).decode(errors="ignore")
                    if sequence[-1:].isalpha() or sequence.endswith("~"):
                        break
                return decode(sequence)

            yield read_posix
        finally:
            termios.tcsetattr(descriptor, termios.TCSADRAIN, saved)


def run(
    data: Data,
    city: prayer.City,
    paint: Painter,
    reminders: Sequence[Reminder] = (),
    start: datetime.date | None = None,
    stream: TextIO | None = None,
) -> int:
    """Shows the calendar until Q; without a terminal, shows the chosen day once."""
    stream = stream or sys.stdout
    chosen = start or data.today
    terminal = getattr(stream, "isatty", lambda: False)() and sys.stdin.isatty()
    if terminal and os.name == "nt":
        terminal = enable_windows_ansi()
    if not terminal:
        print("\n".join(frame(data, chosen, city, paint, reminders)), file=stream)
        return 0
    stream.write("\033[?1049h\033[?25l")  # a screen of its own, without the cursor
    try:
        with keyboard() as read:
            while True:
                lines = frame(data, chosen, city, paint, reminders)
                stream.write("\033[H" + "".join(line + "\033[K\n" for line in lines) + "\033[J")
                stream.flush()
                key = read()
                if key == "quit":
                    break
                chosen = move(chosen, key, data.today)
    except KeyboardInterrupt:
        pass
    finally:
        stream.write("\033[?25h\033[?1049l")
        stream.flush()
    return 0
