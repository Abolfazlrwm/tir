"""``tir live``: a dashboard that updates every second.

A big clock, today's dates in three calendars, the month, and countdowns to the next call to
prayer, the next holiday and Nowruz.
"""

from __future__ import annotations

import datetime
import os
import sys
import time
from collections.abc import Callable, Sequence
from typing import TextIO

from . import astro, holidays, jalali, prayer, render
from .data import Data
from .model import GREGORIAN_MONTHS, HIJRI_MONTHS, SOLAR_MONTHS, WEEKDAYS, WEEKDAYS_EN
from .style import Painter, enable_windows_ansi

WIDTH = render.CALENDAR_WIDTH  # the same width as the calendar of "tir"
PANEL_LABEL = 14
PANEL_VALUE = WIDTH - render.COMPACT_WIDTH - 3 - PANEL_LABEL
TAHVIL_DAYS = 30  # from this many days before Nowruz, count down to the Tahvil

# A clock font three lines high, drawn with half blocks; each glyph is doubled in width.
BIG_DIGITS = {
    "0": ("█▀█", "█ █", "▀▀▀"),
    "1": ("▀█ ", " █ ", "▀▀▀"),
    "2": ("▀▀█", "█▀▀", "▀▀▀"),
    "3": ("▀▀█", " ▀█", "▀▀▀"),
    "4": ("█ █", "▀▀█", "  ▀"),
    "5": ("█▀▀", "▀▀█", "▀▀▀"),
    "6": ("█▀▀", "█▀█", "▀▀▀"),
    "7": ("▀▀█", "  █", "  ▀"),
    "8": ("█▀█", "█▀█", "▀▀▀"),
    "9": ("█▀█", "▀▀█", "▀▀▀"),
    ":": ("▄", "▄", " "),
}
_ASCII_BLOCKS = str.maketrans({"█": "#", "▀": "#", "▄": "."})


def big_text(text: str, unicode: bool = True) -> list[str]:
    """``text`` (digits and colons) in the clock font, as three lines."""
    rows = ["", "", ""]
    for index, character in enumerate(text):
        glyph = BIG_DIGITS[character]
        for row in range(3):
            doubled = "".join(part * 2 for part in glyph[row])
            rows[row] += ("  " if index else "") + doubled
    return rows if unicode else [row.translate(_ASCII_BLOCKS) for row in rows]


def _clip(text: str, width: int, paint: Painter) -> str:
    if len(text) <= width:
        return text
    return text[: width - 1] + ("…" if paint.unicode else "~")


def _boxed(lines: list[tuple[str, int]], paint: Painter) -> list[str]:
    """Centers (text, visible length) pairs in a rounded box of the dashboard's width."""
    glyph = paint.glyph
    inner = WIDTH - 2
    vertical = paint(glyph("vertical"), "border")
    result = [paint(glyph("top_left") + glyph("horizontal") * inner + glyph("top_right"), "border")]
    for text, length in lines:
        left = (inner - length) // 2
        result.append(vertical + " " * left + text + " " * (inner - length - left) + vertical)
    result.append(paint(glyph("bottom_left") + glyph("horizontal") * inner + glyph("bottom_right"), "border"))
    return result


def _progress(today: datetime.date, paint: Painter, width: int) -> str:
    info = jalali.date_info(today)
    passed = jalali.day_of_year(info.month, info.day) / jalali.year_length(info.year)
    filled = round(width * passed)
    return (
        paint(paint.glyph("bar_done") * filled, "bar_done")
        + paint(paint.glyph("bar_todo") * (width - filled), "bar_todo")
        + f" {round(100 * passed):>3}%"
    )


def frame(
    data: Data,
    city: prayer.City,
    now: datetime.datetime,
    paint: Painter,
    official: prayer.PrayerTimes | None = None,
    reminders: Sequence[tuple[datetime.date, str]] = (),
) -> list[str]:
    """One picture of the dashboard at ``now``; ``reminders`` are your coming events."""
    snapshot = data.snapshot()
    today = datetime.date(snapshot.gregorian.year, snapshot.gregorian.month, snapshot.gregorian.day)
    solar, gregorian, hijri = snapshot.solar, snapshot.gregorian, snapshot.hijri

    clock = big_text(now.strftime("%H:%M:%S"), paint.unicode)
    solar_text = f"{WEEKDAYS[solar.weekday]} {solar.day} {SOLAR_MONTHS[solar.month - 1]} {solar.year}"
    others = [
        f"{WEEKDAYS_EN[gregorian.weekday]} {gregorian.day} {GREGORIAN_MONTHS[gregorian.month - 1]} {gregorian.year}"
    ]
    if hijri is not None:
        others.append(f"{hijri.day} {HIJRI_MONTHS[hijri.month - 1]} {hijri.year}")
    others_text = f"  {paint.glyph('dot')}  ".join(others)
    box = _boxed(
        [
            ("", 0),
            *[(paint(row, "day"), len(row)) for row in clock],
            ("", 0),
            (paint(solar_text, "month_name"), len(solar_text)),
            (paint(others_text, "note"), len(others_text)),
        ],
        paint,
    )

    key, moment = prayer.next_azan(city, now, official)
    holiday = holidays.next_holiday(data.year(solar.year), today)
    rows: list[tuple[str, str]] = [
        ("Next azan", paint(f"{prayer.label(key)} {moment:%H:%M}", "time")),
        (
            "",
            paint("in " + render.duration(moment - now, seconds=True), "accent") + f" {paint.glyph('dot')} {city.name}",
        ),
    ]
    if holiday is not None:
        info = jalali.date_info(holiday.date)
        rows += [
            (
                "Next holiday",
                paint(f"{WEEKDAYS[info.weekday]} {info.day} {SOLAR_MONTHS[info.month - 1]}", "holiday")
                + f" {paint.glyph('dot')} "
                + paint(render.relative_days((holiday.date - today).days), "accent"),
            ),
            ("", _clip(paint.fa(holiday.label()), PANEL_VALUE, paint)),
        ]
    coming = astro.coming_nowruz(today)
    if coming is not None:
        new_year, days = coming
        if days <= TAHVIL_DAYS:
            moment = astro.to_minute(astro.tahvil(new_year))
            if moment > now:
                left = moment - now.replace(second=0, microsecond=0)
                rows.append(("Tahvil-e Sal", paint(f"{moment:%H:%M}", "good") + " in " + render.long_duration(left)))
            else:
                rows.append((f"Nowruz {new_year}", paint("Sal-e no mobarak!", "good")))
        else:
            rows.append((f"Nowruz {new_year}", render.relative_days(days)))
    rows.append((str(solar.year), _progress(today, paint, PANEL_VALUE - 5)))
    phase, lit, _ = astro.moon(now)
    rows.append(("Moon", f"{phase}, {round(lit * 100)}% lit"))
    for date, title in list(reminders)[:2]:
        days = (date - today).days
        label = "Today" if days == 0 else render.relative_days(days).capitalize()
        rows.append((label, _clip(paint.fa(title), PANEL_VALUE, paint)))

    month = render.compact_month(snapshot.calendar, paint, f"{SOLAR_MONTHS[solar.month - 1]} {solar.year}", weeks=6)
    body = []
    for index, calendar_line in enumerate(month):
        label, value = rows[index] if index < len(rows) else ("", "")
        body.append(f"{calendar_line}   {paint(label.ljust(PANEL_LABEL), 'label')}{value}".rstrip())

    footer = paint("Ctrl+C to quit", "note")
    if snapshot.source == "time.ir":
        footer += paint(f"  {paint.glyph('dot')}  Powered by ", "note") + paint("https://www.time.ir", "link")
    return [*box, "", *body, "", footer]


def run(
    data: Data,
    city: prayer.City,
    paint: Painter,
    make_data: Callable[[datetime.date], Data],
    stream: TextIO | None = None,
    reminders: Callable[[datetime.date], Sequence[tuple[datetime.date, str]]] | None = None,
) -> int:
    """Redraws the dashboard every second until Ctrl+C."""
    stream = stream or sys.stdout
    terminal = getattr(stream, "isatty", lambda: False)()
    if terminal and os.name == "nt":
        terminal = enable_windows_ansi()
    events = reminders(data.today) if reminders else ()
    if not terminal:  # not a terminal that can redraw: one picture
        print("\n".join(frame(data, city, datetime.datetime.now(), paint, reminders=events)), file=stream)
        return 0
    stream.write("\033[?25l\033[2J")  # hide the cursor, clear the screen
    try:
        while True:
            now = datetime.datetime.now()
            if now.date() != data.today:  # a new day: new dates, calendar, prayer times and events
                data = make_data(now.date())
                events = reminders(data.today) if reminders else ()
            lines = frame(data, city, now, paint, data.prayer_times(city), events)
            stream.write("\033[H" + "".join(line + "\033[K\n" for line in lines) + "\033[J")
            stream.flush()
            time.sleep(max(0.05, 1 - datetime.datetime.now().microsecond / 1_000_000))
    except KeyboardInterrupt:
        pass
    finally:
        stream.write("\033[?25h\n")  # show the cursor again
        stream.flush()
    return 0
