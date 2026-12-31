"""Offline Jalali (Solar Hijri) calendar.

Iran's official calendar is astronomical. From 1210 to 1633 (1831 to 2255 CE) it agrees
with the arithmetic 33-year cycle used here, in which a year is a leap year when its
remainder divided by 33 is 1, 5, 9, 13, 17, 22, 26 or 30.

The offline calendar has no Hijri (lunar) dates and no lunar holidays: those depend on
official moon sightings. It marks Fridays and the fixed solar holidays only.
"""

from __future__ import annotations

import datetime
from typing import Dict, List, Optional, Tuple

from .model import CalendarDay, DateInfo, Event, Snapshot, saturday_based_weekday

MIN_YEAR = 1210
MAX_YEAR = 1633

_LEAP_REMAINDERS = frozenset((1, 5, 9, 13, 17, 22, 26, 30))
# For each remainder of a year divided by 33: the leap years before it in its cycle.
_LEAPS_IN_CYCLE_BEFORE = [sum(1 for leap in _LEAP_REMAINDERS if leap < remainder) for remainder in range(33)]
_REFERENCE_YEAR = 1404
_REFERENCE_NOWRUZ = datetime.date(2025, 3, 21).toordinal()  # 1 Farvardin 1404

# Official holidays that always fall on the same Jalali day.
FIXED_HOLIDAYS: Dict[Tuple[int, int], str] = {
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
        raise ValueError(
            "Jalali year {} is outside the supported range {}-{}".format(
                year, MIN_YEAR, MAX_YEAR
            )
        )


def is_leap(year: int) -> bool:
    """Whether the Jalali year has 366 days (Esfand has 30 days)."""
    _check_year(year)
    return year % 33 in _LEAP_REMAINDERS


def month_length(year: int, month: int) -> int:
    _check_year(year)
    if not 1 <= month <= 12:
        raise ValueError("Jalali month must be 1-12, not {}".format(month))
    if month <= 6:
        return 31
    if month <= 11:
        return 30
    return 30 if is_leap(year) else 29


def _leap_years_before(year: int) -> int:
    """How many leap years the 33-year cycle has from year 0 up to (not including) ``year``."""
    cycles, remainder = divmod(year, 33)
    return cycles * len(_LEAP_REMAINDERS) + _LEAPS_IN_CYCLE_BEFORE[remainder]


_NOWRUZ_OFFSET = _REFERENCE_NOWRUZ - 365 * _REFERENCE_YEAR - _leap_years_before(_REFERENCE_YEAR)


def _nowruz_ordinal(year: int) -> int:
    """Proleptic Gregorian ordinal of 1 Farvardin of the given year."""
    return _NOWRUZ_OFFSET + 365 * year + _leap_years_before(year)


def to_gregorian(year: int, month: int, day: int) -> datetime.date:
    """Converts a Jalali date to a Gregorian ``datetime.date``."""
    if not 1 <= day <= month_length(year, month):
        raise ValueError("invalid Jalali date {}/{}/{}".format(year, month, day))
    if month <= 7:
        days_before_month = (month - 1) * 31
    else:
        days_before_month = 186 + (month - 7) * 30
    return datetime.date.fromordinal(_nowruz_ordinal(year) + days_before_month + day - 1)


def from_gregorian(date: datetime.date) -> Tuple[int, int, int]:
    """Converts a Gregorian date to a Jalali ``(year, month, day)``."""
    year = date.year - 621
    nowruz = _nowruz_ordinal(year)
    if date.toordinal() < nowruz:
        year -= 1
        nowruz = _nowruz_ordinal(year)
    _check_year(year)
    day_of_year = date.toordinal() - nowruz  # 0 on 1 Farvardin
    if day_of_year < 186:
        month_index, day_index = divmod(day_of_year, 31)
    else:
        month_index, day_index = divmod(day_of_year - 186, 30)
        month_index += 6
    return year, month_index + 1, day_index + 1


def _month_pairs(dates: List[datetime.date]) -> List[List[int]]:
    pairs: List[List[int]] = []
    for date in dates:
        pair = [date.month, date.year]
        if pair not in pairs:
            pairs.append(pair)
    return pairs


def offline_snapshot(today: Optional[datetime.date] = None) -> Snapshot:
    """Builds today's dates and this month's calendar without any network access."""
    today = today or datetime.date.today()
    year, month, day = from_gregorian(today)
    weekday = saturday_based_weekday(today)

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
    month_dates = [first_day, last_day]
    return Snapshot(
        source="offline",
        solar=DateInfo(year, month, day, weekday),
        gregorian=DateInfo(today.year, today.month, today.day, weekday),
        hijri=None,
        days=days,
        events=events,
        quote=None,
        months={"solar": [[month, year]], "gregorian": _month_pairs(month_dates)},
    )
