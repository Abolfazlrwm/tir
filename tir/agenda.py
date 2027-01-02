"""``tir agenda``: the coming days in one list: holidays, your events and special days."""

from __future__ import annotations

import datetime
from collections.abc import Sequence
from dataclasses import dataclass

from . import astro, greet, holidays, i18n, jalali
from .data import Data
from .events import Reminder, upcoming
from .model import SOLAR_MONTHS, SOLAR_MONTHS_FA, WEEKDAYS, WEEKDAYS_FA
from .render import cell_width, relative_days, table_row
from .style import Painter

KINDS = ("holiday", "special", "yours", "occasion")
STYLES = {"holiday": "holiday", "special": "good", "yours": "accent", "occasion": ""}
RAMADAN = 9


@dataclass(frozen=True)
class Item:
    date: datetime.date
    title: str
    kind: str  # one of KINDS


def _special_days(year: int, persian: bool) -> list[Item]:
    """Shab-e Yalda, Chaharshanbe Suri and the Tahvil of the next Nowruz, in a Jalali year."""
    items = [
        Item(jalali.to_gregorian(year, 9, 30), "شب یلدا" if persian else "Shab-e Yalda", "special"),
        Item(greet.chaharshanbe_suri(year), "چهارشنبه\u200cسوری" if persian else "Chaharshanbe Suri", "special"),
    ]
    if year < jalali.MAX_YEAR:
        moment = astro.to_minute(astro.tahvil(year + 1))
        if persian:
            title = i18n.digits(f"تحویل سال {year + 1}، ساعت {moment:%H:%M}")
        else:
            title = f"Tahvil-e Sal {year + 1} at {moment:%H:%M} (Tehran time)"
        items.append(Item(moment.date(), title, "special"))
    return items


def collect(
    data: Data,
    today: datetime.date,
    days: int,
    reminders: Sequence[Reminder] = (),
    occasions: bool = False,
    persian: bool = False,
) -> list[Item]:
    """Everything from today to ``days`` days later, in order; ``occasions`` adds the other days of time.ir."""
    end = today + datetime.timedelta(days=days)
    found: list[Item] = []
    for number in range(jalali.from_gregorian(today)[0], jalali.from_gregorian(end)[0] + 1):
        year = data.year(number)
        found += [
            Item(holiday.date, greet.holiday_label(holiday, persian), "holiday")
            for holiday in holidays.official_holidays(year)
        ]
        found += _special_days(number, persian)
        for calendar in year.months:
            for day in calendar.in_month_days():
                hijri = year.hijri_date(calendar.month, day.solar)
                if hijri is not None and hijri[1:] == (RAMADAN, 1):
                    title = "آغاز ماه رمضان" if persian else "Ramadan begins"
                    found.append(Item(jalali.to_gregorian(number, calendar.month, day.solar), title, "special"))
            if occasions:
                for event in calendar.events:
                    if event.is_holiday or event.month != calendar.month:
                        continue
                    title = greet.clean_title(event.title)
                    date = jalali.to_gregorian(number, event.month, event.day)
                    found.append(Item(date, i18n.digits(title) if persian else title, "occasion"))
    for date, reminder in upcoming(reminders, today, days):
        label = reminder.label(date)
        found.append(Item(date, i18n.digits(label) if persian else label, "yours"))
    found = [item for item in found if today <= item.date <= end]
    unique = list(dict.fromkeys(found))
    return sorted(unique, key=lambda item: (item.date, KINDS.index(item.kind)))


def _date_text(date: datetime.date, today: datetime.date, persian: bool) -> str:
    year, month, day = jalali.from_gregorian(date)
    months = SOLAR_MONTHS_FA if persian else SOLAR_MONTHS
    text = f"{day} {months[month - 1]}" + (f" {year}" if year != jalali.from_gregorian(today)[0] else "")
    return i18n.digits(text) if persian else text


def _range_text(today: datetime.date, end: datetime.date, persian: bool) -> str:
    first, last = jalali.from_gregorian(today), jalali.from_gregorian(end)
    months = SOLAR_MONTHS_FA if persian else SOLAR_MONTHS
    start = f"{first[2]} {months[first[1] - 1]}" + (f" {first[0]}" if first[0] != last[0] else "")
    text = f"{start} \u2013 {last[2]} {months[last[1] - 1]} {last[0]}"
    return i18n.digits(text) if persian else text


def _summary(items: Sequence[Item], persian: bool) -> str:
    counts = {kind: sum(item.kind == kind for item in items) for kind in KINDS}
    if persian:
        words = {"holiday": "تعطیل رسمی", "special": "روز ویژه", "yours": "رویداد شما", "occasion": "مناسبت"}
        parts = [i18n.digits(f"{counts[kind]} {words[kind]}") for kind in KINDS if counts[kind]]
        return " · ".join(parts)
    names: dict[str, tuple[str, str]] = {
        "holiday": ("holiday", "holidays"),
        "special": ("special day", "special days"),
        "yours": ("of your events", "of your events"),
        "occasion": ("occasion", "occasions"),
    }
    return " · ".join(f"{counts[kind]} {names[kind][counts[kind] != 1]}" for kind in KINDS if counts[kind])


def view(
    items: Sequence[Item], today: datetime.date, days: int, paint: Painter, persian: bool = False, width: int = 80
) -> list[str]:
    """The agenda as lines: a row a day and item, the day written on its first row only."""
    end = today + datetime.timedelta(days=days)
    rows: list[list[tuple[str, str]]] = []
    previous: datetime.date | None = None
    for item in items:
        first = item.date != previous
        previous = item.date
        distance = (item.date - today).days
        if persian:
            when = i18n.relative_days(distance)
            weekday = WEEKDAYS_FA[jalali.date_info(item.date).weekday]
        else:
            when = relative_days(distance)
            weekday = WEEKDAYS[jalali.date_info(item.date).weekday]
        title = item.title
        if item.kind == "holiday" and not paint.colored:
            title += " *"
        cells = [(when, "note"), (weekday, "weekday"), (_date_text(item.date, today, persian), "title")]
        if not first:
            cells = [("", ""), ("", ""), ("", "")]
        rows.append([*cells, (title, STYLES[item.kind])])
    if persian:
        heading = [(f"برنامهٔ روزهای پیش رو · {_range_text(today, end, True)}", "title")]
        empty = "در این روزها تعطیلی یا رویدادی نیست."
        legend = "* = تعطیل رسمی"
        hint = "tir agenda 60 برای ۶۰ روز، و tir agenda -a با همهٔ مناسبت\u200cها"
    else:
        heading = [(f"Agenda · {_range_text(today, end, False)}", "title")]
        empty = "No holidays or events in these days."
        legend = "* = official holiday"
        hint = "tir agenda 60 for 60 days; tir agenda -a with every occasion"
    summary = _summary(items, persian)
    lines = [table_row(heading, [], paint, persian, width), ""]
    if not rows:
        lines.append(table_row([(empty, "note")], [], paint, persian, width))
        return lines
    columns = [max(cell_width(row[index][0], paint) for row in rows) for index in range(4)]
    lines += [table_row(row, columns, paint, persian, width) for row in rows]
    footer = [summary] + ([legend] if not paint.colored and any(item.kind == "holiday" for item in items) else [])
    lines += ["", table_row([(" · ".join(footer), "note")], [], paint, persian, width)]
    lines.append(table_row([(hint, "note")], [], paint, persian, width))
    return lines
