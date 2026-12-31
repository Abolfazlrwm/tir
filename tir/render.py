"""Draws the dates and the calendar in the terminal."""

from __future__ import annotations

import datetime
from typing import Dict, List, Optional, Sequence

from .model import (
    GREGORIAN_MONTHS,
    GREGORIAN_SEASONS,
    HIJRI_MONTHS,
    SOLAR_MONTHS,
    SOLAR_SEASONS,
    WEEKDAYS_EN,
    WEEKDAYS_FA,
    CalendarDay,
    Snapshot,
)

RESET = "\033[0m"

# The theme: ANSI escape codes for each part of the output. Edit them to change colors.
THEME: Dict[str, str] = {
    "label": "",
    "weekday": "\033[1;34m",  # blue
    "day": "\033[1;36m",  # cyan
    "month_name": "\033[1;35m",  # magenta
    "month": "\033[1;33m",  # yellow
    "year": "\033[36m",  # cyan
    "spring": "\033[1;32m",  # green
    "summer": "\033[1;31m",  # red
    "autumn": "\033[1;33m",  # yellow
    "winter": "\033[1;36m",  # cyan
    "time": "\033[1;31m",  # red
    "title": "\033[1m",  # bold
    "normal": "\033[1m",  # bold, in the terminal's own color (dark and light themes)
    "other_month": "\033[90m",  # grey: days of the previous and next months
    "holiday": "\033[1;31m",  # red: Fridays and official holidays
    "today": "\033[1;32m",  # green
    "small": "\033[2m",  # dim: Hijri and Gregorian day numbers
    "note": "\033[90m",  # grey
    "link": "\033[36m",  # cyan
}

SEASON_STYLES = ("spring", "summer", "autumn", "winter")
WEEK_HEADER = ("Shanbe", "Yek", "Do", "Se", "Chahar", "Panj", "Jom'eh")
CELL_WIDTH = 8  # characters inside the borders of a day
CALENDAR_WIDTH = 7 * (CELL_WIDTH + 2)


class Painter:
    """Wraps text in the escape codes of a style, or leaves it as is without a theme."""

    def __init__(self, theme: Optional[Dict[str, str]] = None):
        self.theme = theme

    @property
    def colored(self) -> bool:
        return bool(self.theme)

    def __call__(self, text: str, style: str) -> str:
        code = self.theme.get(style, "") if self.theme else ""
        return code + text + RESET if code and text else text


# Dates

def date_lines(
    snapshot: Snapshot,
    paint: Painter,
    solar: bool = True,
    gregorian: bool = True,
    hijri: bool = True,
) -> List[str]:
    rows = []
    if solar:
        date = snapshot.solar
        season = (date.month - 1) // 3
        rows.append(
            ("Emruz:", WEEKDAYS_FA[date.weekday], date, SOLAR_MONTHS[date.month - 1], season, SOLAR_SEASONS)
        )
    if gregorian:
        date = snapshot.gregorian
        season = (date.month - 3) % 12 // 3
        rows.append(
            ("Today:", WEEKDAYS_EN[date.weekday], date, GREGORIAN_MONTHS[date.month - 1], season, GREGORIAN_SEASONS)
        )
    if hijri and snapshot.hijri is not None:
        date = snapshot.hijri
        rows.append(("Qamari:", WEEKDAYS_FA[date.weekday], date, HIJRI_MONTHS[date.month - 1], None, None))
    if not rows:
        return []

    label_width = max(len(row[0]) for row in rows)
    weekday_width = max(len(row[1]) for row in rows)
    month_width = max(len(row[3]) for row in rows)
    lines = []
    for label, weekday, date, month_name, season, season_names in rows:
        parts = [
            paint(label.ljust(label_width), "label"),
            " ",
            paint(weekday.ljust(weekday_width), "weekday"),
            "  ",
            paint("{:02d}".format(date.day), "day"),
            " ",
            paint(month_name.rjust(month_width), "month_name"),
            "(",
            paint("{:02d}".format(date.month), "month"),
            ") ",
            paint(str(date.year), "year"),
        ]
        if season is not None:
            parts += ["  ", paint(season_names[season], SEASON_STYLES[season])]
        lines.append("".join(parts))
    return lines


def time_line(now: datetime.datetime, paint: Painter) -> str:
    return "System time: " + paint(now.strftime("%H:%M:%S"), "time")


# Calendar

def _month_range(pairs: Sequence[Sequence[int]], names: Sequence[str]) -> str:
    pairs = [pair for pair in pairs if len(pair) == 2 and 1 <= pair[0] <= 12]
    if not pairs:
        return ""
    (first_month, first_year), (last_month, last_year) = pairs[0], pairs[-1]
    if len(pairs) == 1:
        return "{} {}".format(names[first_month - 1], first_year)
    if first_year == last_year:
        return "{} - {} {}".format(names[first_month - 1], names[last_month - 1], last_year)
    return "{} {} - {} {}".format(names[first_month - 1], first_year, names[last_month - 1], last_year)


def calendar_title(snapshot: Snapshot) -> str:
    parts = []
    for key, names in (("solar", SOLAR_MONTHS), ("gregorian", GREGORIAN_MONTHS), ("hijri", HIJRI_MONTHS)):
        text = _month_range(snapshot.months.get(key) or [], names)
        if text:
            parts.append(text)
    return "  |  ".join(parts)


def _cell_style(day: CalendarDay) -> str:
    if day.is_today:
        return "today"
    if not day.in_month:
        return "other_month"
    if day.is_day_off:
        return "holiday"
    return "normal"


def _number_style(day: CalendarDay) -> str:
    if not day.in_month:
        return "other_month"
    if day.is_day_off:
        return "holiday"
    if day.is_today:
        return "today"
    return "normal"


def _solar_number(day: CalendarDay, paint: Painter) -> str:
    number = "{:02d}".format(day.solar)
    border = _cell_style(day)
    if paint.colored:
        return paint("|   ", border) + paint(number, _number_style(day)) + paint("   |", border)
    # Without colors: [10] is today and *13* an official holiday.
    holiday = day.is_holiday and day.in_month
    if day.is_today and holiday:
        inner = " *[{}]* "
    elif day.is_today:
        inner = "  [{}]  "
    elif holiday:
        inner = "  *{}*  "
    else:
        inner = "   {}   "
    return "|" + inner.format(number) + "|"


def _small_numbers(day: CalendarDay, paint: Painter) -> str:
    border = _cell_style(day)
    style = "small" if day.in_month else "other_month"
    hijri = "{:02d}".format(day.hijri) if day.hijri is not None else "  "
    gregorian = "{:02d}".format(day.gregorian)
    return paint("| ", border) + paint(hijri, style) + "  " + paint(gregorian, style) + paint(" |", border)


def _week_lines(week: Sequence[CalendarDay], paint: Painter) -> List[str]:
    return [
        "".join(paint(" " + "_" * CELL_WIDTH + " ", _cell_style(day)) for day in week),
        "".join(paint("|" + " " * CELL_WIDTH + "|", _cell_style(day)) for day in week),
        "".join(_solar_number(day, paint) for day in week),
        "".join(_small_numbers(day, paint) for day in week),
        "".join(paint("|" + "_" * CELL_WIDTH + "|", _cell_style(day)) for day in week),
    ]


def calendar_lines(snapshot: Snapshot, paint: Painter) -> List[str]:
    lines = []
    title = calendar_title(snapshot)
    if title:
        lines.append(paint(title.center(CALENDAR_WIDTH).rstrip(), "title"))

    top, names = [], []
    for index, name in enumerate(WEEK_HEADER):
        style = "holiday" if index == 6 else "normal"
        top.append(paint(" " + "_" * CELL_WIDTH + " ", style))
        names.append(paint("|" + name.center(CELL_WIDTH) + "|", style))
    lines += ["".join(top), "".join(names)]

    for start in range(0, len(snapshot.days), 7):
        lines += _week_lines(snapshot.days[start:start + 7], paint)

    if not paint.colored:
        lines.append("[10] = today, *10* = official holiday")
    return lines


# Events

def event_lines(snapshot: Snapshot, paint: Painter) -> List[str]:
    today = snapshot.solar
    events = [event for event in snapshot.events if (event.month, event.day) == (today.month, today.day)]
    if not events:
        return [paint("No events for today.", "note")]
    lines = ["Events of today:"]
    for event in events:
        if event.is_holiday:
            lines.append("  * " + paint(event.title, "holiday") + paint(" [holiday]", "note"))
        else:
            lines.append("  - " + event.title)
    return lines


def footer_line(snapshot: Snapshot, paint: Painter) -> str:
    if snapshot.source == "time.ir":
        return paint("Powered by ", "note") + paint("https://www.time.ir", "link")
    return paint("Offline calendar: no Hijri dates and no lunar holidays.", "note")


def render(
    snapshot: Snapshot,
    now: datetime.datetime,
    paint: Painter,
    solar: bool = True,
    gregorian: bool = True,
    hijri: bool = True,
    time: bool = True,
    calendar: bool = True,
    events: bool = False,
) -> str:
    """Returns the whole output; an empty string when every part is turned off."""
    lines = date_lines(snapshot, paint, solar, gregorian, hijri)
    if time:
        lines.append(time_line(now, paint))
    if calendar:
        if lines:
            lines.append("")
        lines += calendar_lines(snapshot, paint)
    if events:
        if lines:
            lines.append("")
        lines += event_lines(snapshot, paint)
    if not lines:
        return ""
    lines += ["", footer_line(snapshot, paint)]
    return "\n".join(lines)
