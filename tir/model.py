"""Data shared by the time.ir reader, the offline calendar and the views."""

from __future__ import annotations

import datetime
from dataclasses import asdict, dataclass, field, replace
from typing import Any

# Week days start from Saturday, as in the Iranian calendar.
WEEKDAYS = ("Shanbeh", "1-Shanbeh", "2-Shanbeh", "3-Shanbeh", "4-Shanbeh", "5-Shanbeh", "Jom'eh")
WEEKDAYS_EN = ("Saturday", "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday")
WEEKDAYS_FA = ("شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنج‌شنبه", "جمعه")
WEEKDAYS_SHORT = ("Sh", "Ye", "Do", "Se", "Ch", "Pa", "Jo")

SOLAR_MONTHS = (
    "Farvardin",
    "Ordibehesht",
    "Khordad",
    "Tir",
    "Mordad",
    "Shahrivar",
    "Mehr",
    "Aban",
    "Azar",
    "Dey",
    "Bahman",
    "Esfand",
)
SOLAR_MONTHS_FA = (
    "فروردین",
    "اردیبهشت",
    "خرداد",
    "تیر",
    "مرداد",
    "شهریور",
    "مهر",
    "آبان",
    "آذر",
    "دی",
    "بهمن",
    "اسفند",
)
GREGORIAN_MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
GREGORIAN_MONTHS_FA = (
    "ژانویه",
    "فوریه",
    "مارس",
    "آوریل",
    "مه",
    "ژوئن",
    "ژوئیه",
    "اوت",
    "سپتامبر",
    "اکتبر",
    "نوامبر",
    "دسامبر",
)
HIJRI_MONTHS = (
    "Moharram",
    "Safar",
    "Rabi'-ol-Avval",
    "Rabi'-os-Sani",
    "Jamadi-ol-Avval",
    "Jamadi-os-Sani",
    "Rajab",
    "Sha'ban",
    "Ramezan",
    "Shavval",
    "Zi-Qa'deh",
    "Zi-Hajjeh",
)
HIJRI_MONTHS_FA = (
    "محرم",
    "صفر",
    "ربیع‌الاول",
    "ربیع‌الثانی",
    "جمادی‌الاول",
    "جمادی‌الثانی",
    "رجب",
    "شعبان",
    "رمضان",
    "شوال",
    "ذی‌القعده",
    "ذی‌الحجه",
)
SOLAR_SEASONS = ("Bahar", "Tabestan", "Pa'eez", "Zemestan")
SOLAR_SEASONS_FA = ("بهار", "تابستان", "پاییز", "زمستان")
GREGORIAN_SEASONS = ("Spring", "Summer", "Autumn", "Winter")


def saturday_based_weekday(date: datetime.date) -> int:
    """Returns 0 for Saturday (Shanbeh) up to 6 for Friday (Jom'eh)."""
    return (date.weekday() + 2) % 7


def solar_season(month: int) -> int:
    """0 = spring ... 3 = winter, for a Jalali month."""
    return (month - 1) // 3


def gregorian_season(month: int) -> int:
    """0 = spring ... 3 = winter, for a Gregorian month in the northern hemisphere."""
    return (month - 3) % 12 // 3


@dataclass(frozen=True)
class DateInfo:
    year: int
    month: int
    day: int
    weekday: int  # 0 = Saturday ... 6 = Friday


@dataclass(frozen=True)
class CalendarDay:
    solar: int  # day of the Jalali month
    gregorian: int  # day of the Gregorian month
    hijri: int | None  # day of the Hijri month, None when it is not known
    in_month: bool  # False for the days of the previous and next months
    is_today: bool = False
    is_holiday: bool = False  # official holiday
    is_weekend: bool = False  # Friday

    @property
    def is_day_off(self) -> bool:
        return self.is_holiday or self.is_weekend


@dataclass(frozen=True)
class Event:
    month: int  # Jalali month
    day: int  # Jalali day
    title: str
    is_holiday: bool = False
    date_string: str = ""  # the date the event is based on, e.g. "۲۷ رجب"


@dataclass(frozen=True)
class Quote:
    text: str
    author: str


@dataclass(frozen=True)
class MonthCalendar:
    """One Jalali month, as whole weeks from Saturday to Friday."""

    year: int
    month: int
    days: list[CalendarDay]
    events: list[Event] = field(default_factory=list)
    # The months each calendar shows, as [month, year] pairs, e.g.
    # {"solar": [[10, 1405]], "gregorian": [[12, 2026], [1, 2027]], "hijri": [[7, 1448], [8, 1448]]}
    months: dict[str, list[list[int]]] = field(default_factory=dict)
    source: str = "offline"  # "time.ir" or "offline"

    def in_month_days(self) -> list[CalendarDay]:
        return [day for day in self.days if day.in_month]

    def day(self, number: int) -> CalendarDay | None:
        for day in self.days:
            if day.in_month and day.solar == number:
                return day
        return None

    def events_on(self, day: int) -> list[Event]:
        return [event for event in self.events if (event.month, event.day) == (self.month, day)]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MonthCalendar:
        return cls(
            year=data["year"],
            month=data["month"],
            days=[CalendarDay(**day) for day in data["days"]],
            events=[Event(**event) for event in data.get("events", [])],
            months={name: [list(pair) for pair in pairs] for name, pairs in data.get("months", {}).items()},
            source=data.get("source", "offline"),
        )


@dataclass(frozen=True)
class YearCalendar:
    """The twelve months of a Jalali year."""

    year: int
    months: list[MonthCalendar]
    # The official Hijri date [year, month, day] of every day of the year, in order;
    # empty when it is not known (offline).
    hijri_days: list[list[int]] = field(default_factory=list)
    source: str = "offline"

    def month(self, number: int) -> MonthCalendar:
        return self.months[number - 1]

    def with_today(self, today: tuple[int, int, int]) -> YearCalendar:
        """The same year with ``today`` (Jalali year, month and day) marked as today."""
        months = []
        for calendar in self.months:
            days = [
                replace(day, is_today=day.in_month and (self.year, calendar.month, day.solar) == today)
                for day in calendar.days
            ]
            months.append(replace(calendar, days=days))
        return replace(self, months=months)

    def hijri_date(self, month: int, day: int) -> tuple[int, int, int] | None:
        index = (month - 1) * 31 + day - 1 if month <= 7 else 186 + (month - 7) * 30 + day - 1
        if 0 <= index < len(self.hijri_days):
            hijri_year, hijri_month, hijri_day = self.hijri_days[index]
            return hijri_year, hijri_month, hijri_day
        return None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> YearCalendar:
        return cls(
            year=data["year"],
            months=[MonthCalendar.from_dict(month) for month in data["months"]],
            hijri_days=[list(item) for item in data.get("hijri_days", [])],
            source=data.get("source", "offline"),
        )


@dataclass(frozen=True)
class Snapshot:
    """What time.ir says about today."""

    source: str  # "time.ir" or "offline"
    solar: DateInfo
    gregorian: DateInfo
    hijri: DateInfo | None
    calendar: MonthCalendar  # this month
    quote: Quote | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Snapshot:
        hijri = data.get("hijri")
        quote = data.get("quote")
        return cls(
            source=data["source"],
            solar=DateInfo(**data["solar"]),
            gregorian=DateInfo(**data["gregorian"]),
            hijri=DateInfo(**hijri) if hijri else None,
            calendar=MonthCalendar.from_dict(data["calendar"]),
            quote=Quote(**quote) if quote else None,
        )
