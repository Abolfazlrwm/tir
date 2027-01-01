"""The Jalali (Solar Hijri) calendar, computed locally.

Iran's official calendar is astronomical. From 1210 to 1633 (1831 to 2255 CE) it agrees
with the arithmetic 33-year cycle used here, in which a year is a leap year when its
remainder divided by 33 is 1, 5, 9, 13, 17, 22, 26 or 30.

Calendars computed here have no Hijri (lunar) dates and no lunar holidays: those depend on
official moon sightings. They mark Fridays and the fixed solar holidays only.
"""

from __future__ import annotations

import datetime

from .model import CalendarDay, DateInfo, Event, MonthCalendar, Snapshot, YearCalendar, saturday_based_weekday

MIN_YEAR = 1210
MAX_YEAR = 1633

_LEAP_REMAINDERS = frozenset((1, 5, 9, 13, 17, 22, 26, 30))
# For each remainder of a year divided by 33: the leap years before it in its cycle.
_LEAPS_IN_CYCLE_BEFORE = [sum(1 for leap in _LEAP_REMAINDERS if leap < remainder) for remainder in range(33)]
_REFERENCE_YEAR = 1404
_REFERENCE_NOWRUZ = datetime.date(2025, 3, 21).toordinal()  # 1 Farvardin 1404

# Official holidays that always fall on the same Jalali day.
FIXED_HOLIDAYS: dict[tuple[int, int], str] = {
    (1, 1): "عید نوروز",
    (1, 2): "عید نوروز",
    (1, 3): "عید نوروز",
    (1, 4): "عید نوروز",
    (1, 12): "روز جمهوری اسلامی",
    (1, 13): "روز طبیعت",
    (3, 14): "رحلت امام خمینی",
    (3, 15): "قیام ۱۵ خرداد",
    (11, 22): "پیروزی انقلاب اسلامی",
    (12, 29): "روز ملی شدن صنعت نفت",
}


def _check_year(year: int) -> None:
    if not MIN_YEAR <= year <= MAX_YEAR:
        raise ValueError(f"Jalali year {year} is outside the supported range {MIN_YEAR}-{MAX_YEAR}")


def is_leap(year: int) -> bool:
    """Whether the Jalali year has 366 days (Esfand has 30 days)."""
    _check_year(year)
    return year % 33 in _LEAP_REMAINDERS


def year_length(year: int) -> int:
    return 366 if is_leap(year) else 365


def month_length(year: int, month: int) -> int:
    _check_year(year)
    if not 1 <= month <= 12:
        raise ValueError(f"Jalali month must be 1-12, not {month}")
    if month <= 6:
        return 31
    if month <= 11:
        return 30
    return 30 if is_leap(year) else 29


def day_of_year(month: int, day: int) -> int:
    """1 for 1 Farvardin up to 365 or 366 for the last day of Esfand."""
    if month <= 7:
        return (month - 1) * 31 + day
    return 186 + (month - 7) * 30 + day


def _leap_years_before(year: int) -> int:
    """How many leap years the 33-year cycle has from year 0 up to (not including) ``year``."""
    cycles, remainder = divmod(year, 33)
    return cycles * len(_LEAP_REMAINDERS) + _LEAPS_IN_CYCLE_BEFORE[remainder]


_NOWRUZ_OFFSET = _REFERENCE_NOWRUZ - 365 * _REFERENCE_YEAR - _leap_years_before(_REFERENCE_YEAR)


def _nowruz_ordinal(year: int) -> int:
    """Proleptic Gregorian ordinal of 1 Farvardin of the given year."""
    return _NOWRUZ_OFFSET + 365 * year + _leap_years_before(year)


def nowruz(year: int) -> datetime.date:
    """The Gregorian date of 1 Farvardin of the Jalali year."""
    _check_year(year)
    return datetime.date.fromordinal(_nowruz_ordinal(year))


def to_gregorian(year: int, month: int, day: int) -> datetime.date:
    """Converts a Jalali date to a Gregorian ``datetime.date``."""
    if not 1 <= day <= month_length(year, month):
        raise ValueError(f"invalid Jalali date {year}/{month}/{day}")
    return datetime.date.fromordinal(_nowruz_ordinal(year) + day_of_year(month, day) - 1)


def from_gregorian(date: datetime.date) -> tuple[int, int, int]:
    """Converts a Gregorian date to a Jalali ``(year, month, day)``."""
    year = date.year - 621
    first_day = _nowruz_ordinal(year)
    if date.toordinal() < first_day:
        year -= 1
        first_day = _nowruz_ordinal(year)
    _check_year(year)
    index = date.toordinal() - first_day  # 0 on 1 Farvardin
    if index < 186:
        month_index, day_index = divmod(index, 31)
    else:
        month_index, day_index = divmod(index - 186, 30)
        month_index += 6
    return year, month_index + 1, day_index + 1


def date_info(date: datetime.date) -> DateInfo:
    """The Jalali date of a Gregorian date, with its week day."""
    year, month, day = from_gregorian(date)
    return DateInfo(year, month, day, saturday_based_weekday(date))


def difference(start: datetime.date, end: datetime.date) -> tuple[int, int, int]:
    """Whole years, months and days from ``start`` to ``end`` in the Jalali calendar."""
    if end < start:
        raise ValueError("the end is before the start")
    start_year, start_month, start_day = from_gregorian(start)
    end_year, end_month, end_day = from_gregorian(end)
    years, months, days = end_year - start_year, end_month - start_month, end_day - start_day
    if days < 0:
        months -= 1
        previous_year, previous_month = (end_year, end_month - 1) if end_month > 1 else (end_year - 1, 12)
        days += month_length(previous_year, previous_month)
    if months < 0:
        years -= 1
        months += 12
    return years, months, days


def next_anniversary(date: datetime.date, today: datetime.date) -> datetime.date | None:
    """The next Jalali anniversary of ``date`` from today on; 30 Esfand falls on 29 Esfand."""
    _, month, day = from_gregorian(date)
    year = from_gregorian(today)[0]
    for candidate_year in (year, year + 1):
        if candidate_year > MAX_YEAR:
            return None
        candidate = to_gregorian(candidate_year, month, min(day, month_length(candidate_year, month)))
        if candidate >= today:
            return candidate
    return None


def _month_pairs(dates: list[datetime.date]) -> list[list[int]]:
    pairs: list[list[int]] = []
    for date in dates:
        pair = [date.month, date.year]
        if pair not in pairs:
            pairs.append(pair)
    return pairs


def month_calendar(year: int, month: int, today: datetime.date | None = None) -> MonthCalendar:
    """A Jalali month as whole weeks, with Fridays and the fixed solar holidays marked."""
    first_day = to_gregorian(year, month, 1)
    last_day = to_gregorian(year, month, month_length(year, month))
    grid_start = first_day - datetime.timedelta(days=saturday_based_weekday(first_day))
    grid_end = last_day + datetime.timedelta(days=6 - saturday_based_weekday(last_day))

    days = []
    current = grid_start
    while current <= grid_end:
        _, current_month, current_day = from_gregorian(current)
        days.append(
            CalendarDay(
                solar=current_day,
                gregorian=current.day,
                hijri=None,
                in_month=current_month == month,
                is_today=current == today,
                is_holiday=(current_month, current_day) in FIXED_HOLIDAYS,
                is_weekend=saturday_based_weekday(current) == 6,
            )
        )
        current += datetime.timedelta(days=1)

    events = [
        Event(month=event_month, day=event_day, title=title, is_holiday=True)
        for (event_month, event_day), title in sorted(FIXED_HOLIDAYS.items())
        if event_month == month
    ]
    return MonthCalendar(
        year=year,
        month=month,
        days=days,
        events=events,
        months={"solar": [[month, year]], "gregorian": _month_pairs([first_day, last_day])},
        source="offline",
    )


def year_calendar(year: int, today: datetime.date | None = None) -> YearCalendar:
    return YearCalendar(
        year=year,
        months=[month_calendar(year, month, today) for month in range(1, 13)],
        source="offline",
    )


def offline_snapshot(today: datetime.date | None = None) -> Snapshot:
    """Today's dates and this month's calendar, without any network access."""
    today = today or datetime.date.today()
    solar = date_info(today)
    return Snapshot(
        source="offline",
        solar=solar,
        gregorian=DateInfo(today.year, today.month, today.day, solar.weekday),
        hijri=None,
        calendar=month_calendar(solar.year, solar.month, today),
        quote=None,
    )
