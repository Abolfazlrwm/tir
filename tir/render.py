"""Everything tir prints, as lists of lines."""

from __future__ import annotations

import datetime
from collections.abc import Sequence

from . import jalali, prayer
from .holidays import Holiday
from .model import (
    GREGORIAN_MONTHS,
    GREGORIAN_SEASONS,
    HIJRI_MONTHS,
    SOLAR_MONTHS,
    SOLAR_SEASONS,
    WEEKDAYS,
    WEEKDAYS_EN,
    WEEKDAYS_SHORT,
    CalendarDay,
    DateInfo,
    Event,
    MonthCalendar,
    Snapshot,
    YearCalendar,
    gregorian_season,
    saturday_based_weekday,
    solar_season,
)
from .style import Painter

STYLES = ("modern", "classic", "compact")
SEASON_STYLES = ("spring", "summer", "autumn", "winter")
WEEK_HEADER = ("Shanbe", "Yek", "Do", "Se", "Chahar", "Panj", "Jom'eh")
CELL_WIDTH = 8  # characters inside the borders of a day
CALENDAR_WIDTH = 7 * (CELL_WIDTH + 1) + 1  # modern calendar
CLASSIC_WIDTH = 7 * (CELL_WIDTH + 2)  # classic calendar
COMPACT_WIDTH = 7 * 3  # compact month
YEAR_GAP = 3


# Dates


def date_lines(
    snapshot: Snapshot,
    paint: Painter,
    solar: bool = True,
    gregorian: bool = True,
    hijri: bool = True,
) -> list[str]:
    """The dates of today, one calendar per line."""
    # (label, week day, date, month name, season, names of the seasons)
    rows: list[tuple[str, str, DateInfo, str, int | None, Sequence[str] | None]] = []
    if solar:
        date = snapshot.solar
        rows.append(
            (
                "Emruz:",
                WEEKDAYS[date.weekday],
                date,
                SOLAR_MONTHS[date.month - 1],
                solar_season(date.month),
                SOLAR_SEASONS,
            )
        )
    if gregorian:
        date = snapshot.gregorian
        rows.append(
            (
                "Today:",
                WEEKDAYS_EN[date.weekday],
                date,
                GREGORIAN_MONTHS[date.month - 1],
                gregorian_season(date.month),
                GREGORIAN_SEASONS,
            )
        )
    if hijri and snapshot.hijri is not None:
        date = snapshot.hijri
        rows.append(("Qamari:", WEEKDAYS[date.weekday], date, HIJRI_MONTHS[date.month - 1], None, None))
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
            paint(f"{date.day:02d}", "day"),
            " ",
            paint(month_name.rjust(month_width), "month_name"),
            "(",
            paint(f"{date.month:02d}", "month"),
            ") ",
            paint(str(date.year), "year"),
        ]
        if season is not None and season_names is not None:
            parts += ["  ", paint(season_names[season], SEASON_STYLES[season])]
        lines.append("".join(parts))
    return lines


def time_line(now: datetime.datetime, paint: Painter) -> str:
    return paint("System time:", "label") + " " + paint(now.strftime("%H:%M:%S"), "time")


def solar_text(date: datetime.date) -> str:
    """e.g. "5-Shanbeh 10 Dey 1405"."""
    info = jalali.date_info(date)
    return f"{WEEKDAYS[info.weekday]} {info.day} {SOLAR_MONTHS[info.month - 1]} {info.year}"


def gregorian_text(date: datetime.date) -> str:
    """e.g. "Thursday 31 December 2026"."""
    return f"{WEEKDAYS_EN[saturday_based_weekday(date)]} {date.day} {GREGORIAN_MONTHS[date.month - 1]} {date.year}"


def relative_days(days: int) -> str:
    if days == 0:
        return "today"
    if days == 1:
        return "tomorrow"
    if days == -1:
        return "yesterday"
    if days > 0:
        return f"in {days} days"
    return f"{-days} days ago"


# Month titles


def _month_range(pairs: Sequence[Sequence[int]], names: Sequence[str], dash: str) -> str:
    pairs = [pair for pair in pairs if len(pair) == 2 and 1 <= pair[0] <= 12]
    if not pairs:
        return ""
    (first_month, first_year), (last_month, last_year) = pairs[0], pairs[-1]
    if len(pairs) == 1:
        return f"{names[first_month - 1]} {first_year}"
    if first_year == last_year:
        return f"{names[first_month - 1]} {dash} {names[last_month - 1]} {last_year}"
    return f"{names[first_month - 1]} {first_year} {dash} {names[last_month - 1]} {last_year}"


def month_title(calendar: MonthCalendar, paint: Painter) -> str:
    """e.g. "Dey 1405 · December 2026 – January 2027 · Rajab – Sha'ban 1448"."""
    parts = []
    for key, names in (("solar", SOLAR_MONTHS), ("gregorian", GREGORIAN_MONTHS), ("hijri", HIJRI_MONTHS)):
        text = _month_range(calendar.months.get(key) or [], names, paint.glyph("dash"))
        if text:
            parts.append(text)
    return " {} ".format(paint.glyph("dot")).join(parts)


# Modern calendar


def _markers(day: CalendarDay, width: int = CELL_WIDTH) -> str:
    """The Jalali day centered in a cell; without colors [10] is today and *13* a holiday."""
    number = str(day.solar)
    cell = [" "] * width
    end = width // 2 + 1  # the last digit is at the same place in every cell
    start = end - len(number)
    cell[start:end] = list(number)
    holiday = day.is_holiday and day.in_month
    left, right = start, end
    if day.is_today:
        cell[left - 1], cell[right] = "[", "]"
        left, right = left - 1, right + 1
    if holiday:
        cell[left - 1], cell[right] = "*", "*"
    return "".join(cell)


def _modern_big(day: CalendarDay, paint: Painter) -> str:
    if not paint.colored:
        return _markers(day)
    number = str(day.solar).rjust(2)
    text = " " * 3 + number + " " * 3
    if day.is_today:
        return paint(text, "today_cell")
    if not day.in_month:
        return paint(text, "other_month")
    return paint(text, "holiday" if day.is_day_off else "normal")


def _modern_small(day: CalendarDay, paint: Painter) -> str:
    hijri = f"{day.hijri:>2}" if day.hijri is not None else "  "
    text = f" {hijri}  {day.gregorian:>2} "
    if day.is_today:
        return paint(text, "today_cell")
    return paint(text, "small" if day.in_month else "other_month")


def modern_calendar(calendar: MonthCalendar, paint: Painter, title: bool = True) -> list[str]:
    glyph = paint.glyph
    line = glyph("horizontal") * CELL_WIDTH
    vertical = paint(glyph("vertical"), "border")
    lines = []
    if title:
        lines.append(paint(month_title(calendar, paint).center(CALENDAR_WIDTH).rstrip(), "title"))
    lines.append(paint(glyph("top_left") + glyph("top_tee").join([line] * 7) + glyph("top_right"), "border"))
    names = [
        paint(name.center(CELL_WIDTH), "holiday" if index == 6 else "header") for index, name in enumerate(WEEK_HEADER)
    ]
    lines.append(vertical + vertical.join(names) + vertical)
    separator = paint(glyph("left_tee") + glyph("cross").join([line] * 7) + glyph("right_tee"), "border")
    for start in range(0, len(calendar.days), 7):
        week = calendar.days[start : start + 7]
        lines.append(separator)
        lines.append(vertical + vertical.join(_modern_big(day, paint) for day in week) + vertical)
        lines.append(vertical + vertical.join(_modern_small(day, paint) for day in week) + vertical)
    lines.append(paint(glyph("bottom_left") + glyph("bottom_tee").join([line] * 7) + glyph("bottom_right"), "border"))
    if not paint.colored:
        lines.append("[10] = today, *10* = official holiday")
    return lines


# Classic calendar (the look of the original tir)


def _classic_style(day: CalendarDay) -> str:
    if day.is_today:
        return "today"
    if not day.in_month:
        return "other_month"
    return "holiday" if day.is_day_off else "normal"


def _classic_number_style(day: CalendarDay) -> str:
    if not day.in_month:
        return "other_month"
    if day.is_day_off:
        return "holiday"
    return "today" if day.is_today else "normal"


def _classic_number(day: CalendarDay, paint: Painter) -> str:
    if not paint.colored:
        return "|" + _classic_marked(day) + "|"
    border = _classic_style(day)
    number = f"{day.solar:02d}"
    return paint("|   ", border) + paint(number, _classic_number_style(day)) + paint("   |", border)


def _classic_marked(day: CalendarDay) -> str:
    number = f"{day.solar:02d}"
    holiday = day.is_holiday and day.in_month
    if day.is_today and holiday:
        return f" *[{number}]* "
    if day.is_today:
        return f"  [{number}]  "
    if holiday:
        return f"  *{number}*  "
    return f"   {number}   "


def _classic_small(day: CalendarDay, paint: Painter) -> str:
    border = _classic_style(day)
    style = "small" if day.in_month else "other_month"
    hijri = f"{day.hijri:02d}" if day.hijri is not None else "  "
    return paint("| ", border) + paint(hijri, style) + "  " + paint(f"{day.gregorian:02d}", style) + paint(" |", border)


def classic_calendar(calendar: MonthCalendar, paint: Painter, title: bool = True) -> list[str]:
    lines = []
    if title:
        lines.append(paint(month_title(calendar, paint).center(CLASSIC_WIDTH).rstrip(), "title"))
    top, names = [], []
    for index, name in enumerate(WEEK_HEADER):
        style = "holiday" if index == 6 else "normal"
        top.append(paint(" " + "_" * CELL_WIDTH + " ", style))
        names.append(paint("|" + name.center(CELL_WIDTH) + "|", style))
    lines += ["".join(top), "".join(names)]
    for start in range(0, len(calendar.days), 7):
        week = calendar.days[start : start + 7]
        lines.append("".join(paint(" " + "_" * CELL_WIDTH + " ", _classic_style(day)) for day in week))
        lines.append("".join(paint("|" + " " * CELL_WIDTH + "|", _classic_style(day)) for day in week))
        lines.append("".join(_classic_number(day, paint) for day in week))
        lines.append("".join(_classic_small(day, paint) for day in week))
        lines.append("".join(paint("|" + "_" * CELL_WIDTH + "|", _classic_style(day)) for day in week))
    if not paint.colored:
        lines.append("[10] = today, *10* = official holiday")
    return lines


# Compact months and the year


def _compact_day(day: CalendarDay, paint: Painter) -> str:
    if not day.in_month:
        return "   "
    if not paint.colored:
        marker = ">" if day.is_today else "*" if day.is_holiday else ""
        return (marker + str(day.solar)).rjust(3)
    if day.is_today:
        return " " + paint(f"{day.solar:>2}", "today_cell")
    return " " + paint(f"{day.solar:>2}", "holiday" if day.is_day_off else "normal")


def compact_month(calendar: MonthCalendar, paint: Painter, title: str = "", weeks: int = 0) -> list[str]:
    """A small month, 21 characters wide; ``weeks`` pads it to that many weeks."""
    header = "".join(
        paint(" " + name, "holiday" if index == 6 else "header") for index, name in enumerate(WEEKDAYS_SHORT)
    )
    lines = [paint(title.center(COMPACT_WIDTH), "title")] if title else []
    lines.append(header)
    count = 0
    for start in range(0, len(calendar.days), 7):
        week = calendar.days[start : start + 7]
        if not any(day.in_month for day in week):
            continue
        lines.append("".join(_compact_day(day, paint) for day in week))
        count += 1
    while count < weeks:
        lines.append(" " * COMPACT_WIDTH)
        count += 1
    return lines


def year_view(year: YearCalendar, paint: Painter, columns: int = 3) -> list[str]:
    width = columns * COMPACT_WIDTH + (columns - 1) * YEAR_GAP
    holidays = sum(1 for month in year.months for day in month.in_month_days() if day.is_holiday)
    summary = "{}  {}  {} days  {}  {} official holidays".format(
        year.year, paint.glyph("dot"), jalali.year_length(year.year), paint.glyph("dot"), holidays
    )
    lines = [paint(summary.center(width).rstrip(), "title")]
    for row in range(0, 12, columns):
        blocks = [
            compact_month(month, paint, SOLAR_MONTHS[month.month - 1], weeks=6)
            for month in year.months[row : row + columns]
        ]
        lines.append("")
        for parts in zip(*blocks, strict=True):
            lines.append((" " * YEAR_GAP).join(parts).rstrip())
    if not paint.colored:
        lines += ["", ">10 = today, *10 = official holiday"]
    return lines


def month_view(calendar: MonthCalendar, paint: Painter, style: str = "modern") -> list[str]:
    if style == "classic":
        return classic_calendar(calendar, paint)
    if style == "compact":
        lines = compact_month(calendar, paint)
        if not paint.colored:
            lines.append(">10 = today, *10 = official holiday")
        return [paint(month_title(calendar, paint), "title")] + [line.rstrip() for line in lines]
    return modern_calendar(calendar, paint)


# Year progress and the next holiday


def progress_line(today: datetime.date, paint: Painter, width: int = 32) -> str:
    """The year as a progress bar, and the days until Nowruz."""
    info = jalali.date_info(today)
    total = jalali.year_length(info.year)
    passed = jalali.day_of_year(info.month, info.day)
    filled = round(width * passed / total)
    bar = paint(paint.glyph("bar_done") * filled, "bar_done") + paint(
        paint.glyph("bar_todo") * (width - filled), "bar_todo"
    )
    parts = ["{} {} {:>3}%".format(paint(str(info.year), "year"), bar, round(100 * passed / total))]
    if info.year < jalali.MAX_YEAR:
        days = (jalali.nowruz(info.year + 1) - today).days
        parts.append("{} {}".format(paint(f"Nowruz {info.year + 1}", "accent"), relative_days(days)))
    return "  {}  ".format(paint.glyph("dot")).join(parts)


def holiday_line(holiday: Holiday | None, today: datetime.date, paint: Painter, persian: bool = False) -> str:
    if holiday is None:
        return ""
    date = holiday.date
    info = jalali.date_info(date)
    dot = paint.glyph("dot")
    return "{} {}  {}  {}  {}  {}".format(
        paint("Next holiday:", "label"),
        paint(f"{WEEKDAYS[info.weekday]} {info.day} {SOLAR_MONTHS[info.month - 1]}", "holiday"),
        dot,
        holiday.label(persian),
        dot,
        paint(relative_days((date - today).days), "accent"),
    )


def azan_line(
    key: str, moment: datetime.datetime, city: str, now: datetime.datetime, paint: Painter, persian: bool = False
) -> str:
    """e.g. "Next azan:    Azan-e Zohr 11:39  ·  in 4h 40m  ·  Gonabad"."""
    dot = paint.glyph("dot")
    return "{} {}  {}  {}  {}  {}".format(
        paint("Next azan:".ljust(len("Next holiday:")), "label"),
        paint(f"{prayer.label(key, persian)} {moment:%H:%M}", "time"),
        dot,
        paint("in " + duration(moment - now), "accent"),
        dot,
        city,
    )


# Events


def event_lines(events: Sequence[Event], paint: Painter, empty: str = "No events for today.") -> list[str]:
    if not events:
        return [paint(empty, "note")]
    lines = []
    for event in events:
        if event.is_holiday:
            lines.append("  * " + paint(event.title, "holiday") + paint(" [holiday]", "note"))
        else:
            lines.append("  - " + event.title)
    return lines


def month_event_lines(calendar: MonthCalendar, paint: Painter) -> list[str]:
    if not calendar.events:
        return [paint("No events in this month.", "note")]
    lines = []
    for event in sorted(calendar.events, key=lambda item: item.day):
        date = f"{event.day:>2} {SOLAR_MONTHS[event.month - 1]}"
        style = "holiday" if event.is_holiday else "normal"
        lines.append("  " + paint(date.ljust(14), style) + event.title)
    return lines


# Holidays


def holidays_view(
    year: YearCalendar, holidays: Sequence[Holiday], today: datetime.date, paint: Painter, persian: bool = False
) -> list[str]:
    upcoming = [holiday for holiday in holidays if holiday.date >= today]
    source = "time.ir" if year.source == "time.ir" else "offline: fixed solar holidays only"
    lines = [
        "{}  {}  {} days, {} to come  {}".format(
            paint(f"Official holidays of {year.year}", "title"),
            paint.glyph("dot"),
            len(holidays),
            len(upcoming),
            paint(f"({source})", "note"),
        ),
        "",
    ]
    next_date = upcoming[0].date if upcoming else None
    for holiday in holidays:
        date = holiday.date
        info = jalali.date_info(date)
        days = (date - today).days
        when = "passed" if days < 0 else relative_days(days)
        solar = f"{WEEKDAYS[info.weekday]:>9}  {info.day:>2} {SOLAR_MONTHS[info.month - 1]:<11}"
        gregorian = f"{date.day:>2} {GREGORIAN_MONTHS[date.month - 1][:3]} {date.year}"
        row = f"  {solar}  {gregorian}  {when:<11}  {holiday.label(persian)}"
        if days < 0:
            lines.append(paint(row, "note"))
        elif date == next_date:
            lines.append(paint(row, "accent"))
        else:
            lines.append(row)
    return lines


# Converting dates


def convert_view(
    date: datetime.date,
    today: datetime.date,
    year: YearCalendar | None,
    paint: Painter,
    events: bool = False,
) -> list[str]:
    info = jalali.date_info(date)
    rows = [
        ("Jalali", paint(solar_text(date), "month_name")),
        ("Gregorian", paint(gregorian_text(date), "weekday")),
    ]
    hijri = year.hijri_date(info.month, info.day) if year is not None and year.year == info.year else None
    if hijri is not None:
        rows.append(("Hijri", f"{hijri[2]} {HIJRI_MONTHS[hijri[1] - 1]} {hijri[0]}"))
    else:
        rows.append(("Hijri", paint("unknown (time.ir gives official Hijri dates for this year only)", "note")))
    rows.append(
        (
            "Day",
            "{} of {}  {}  {}".format(
                jalali.day_of_year(info.month, info.day),
                jalali.year_length(info.year),
                paint.glyph("dot"),
                relative_days((date - today).days),
            ),
        )
    )
    day_events: list[Event] = []
    if year is not None and year.year == info.year:
        calendar = year.month(info.month)
        day = calendar.day(info.day)
        day_events = calendar.events_on(info.day)
        if day is not None and day.is_holiday:
            titles = [event.title for event in day_events if event.is_holiday] or [event.title for event in day_events]
            rows.append(("Holiday", paint(Holiday(info.year, info.month, info.day, titles).label(), "holiday")))
    if saturday_based_weekday(date) == 6:
        rows.append(("Weekend", "Jom'eh (Friday)"))
    lines = ["{} {}".format(paint(label.ljust(9), "label"), value) for label, value in rows]
    if events:
        lines += ["", *event_lines(day_events, paint, "No events on this day.")]
    return lines


# Prayer times


def duration(delta: datetime.timedelta, seconds: bool = False) -> str:
    """e.g. "4h 40m", or "4h 40m 12s" with the seconds."""
    total = max(0, int(delta.total_seconds()))
    hours, rest = divmod(total, 3600)
    minutes, rest = divmod(rest, 60)
    if seconds:
        return f"{hours}h {minutes:02d}m {rest:02d}s" if hours else f"{minutes}m {rest:02d}s"
    return f"{hours}h {minutes:02d}m" if hours else f"{minutes}m"


def prayer_view(times: prayer.PrayerTimes, now: datetime.datetime, paint: Painter, persian: bool = False) -> list[str]:
    info = jalali.date_info(times.date)
    header = "{}  {}  {}  {}  {}".format(
        paint("Oghat-e Shar'i", "title"),
        paint.glyph("dot"),
        paint(times.place, "accent"),
        paint.glyph("dot"),
        f"{WEEKDAYS[info.weekday]} {info.day} {SOLAR_MONTHS[info.month - 1]} {info.year}",
    )
    lines = [header, ""]
    upcoming = prayer.next_prayer(times, now) if times.date == now.date() else None
    width = max(len(persian_name if persian else name) for _, name, persian_name in prayer.PRAYERS)
    for key, name, persian_name in prayer.PRAYERS:
        label = (persian_name if persian else name).ljust(width)
        row = "  {}  {}".format(paint(label, "label"), paint(times.times[key], "time"))
        if upcoming is not None and upcoming[0] == key:
            row += "  {} {}".format(
                paint(paint.glyph("arrow") + " next", "accent"), paint("in " + duration(upcoming[1] - now), "accent")
            )
        lines.append(row)
    lines.append("")
    if times.source == "time.ir":
        lines.append(paint("Official times of time.ir.", "note"))
    else:
        lines.append(paint("Computed locally (method of the Institute of Geophysics, about +/-1 minute).", "note"))
    return lines


def cities_view(paint: Painter) -> list[str]:
    lines = [paint("Cities (tir azan <city>):", "title")]
    names = [f"{city.name} ({city.key})" if city.key != city.name.lower() else city.name for city in prayer.CITIES]
    width = max(len(name) for name in names) + 2
    for start in range(0, len(names), 3):
        lines.append("  " + "".join(name.ljust(width) for name in names[start : start + 3]).rstrip())
    return lines


def footer_line(source: str, paint: Painter) -> str:
    if source == "time.ir":
        return paint("Powered by ", "note") + paint("https://www.time.ir", "link")
    return paint("Offline calendar: no Hijri dates and no lunar holidays.", "note")


def today_cell(snapshot: Snapshot) -> CalendarDay | None:
    for day in snapshot.calendar.days:
        if day.is_today:
            return day
    return None
