"""Data shared by the time.ir reader, the offline calendar and the renderer."""

from __future__ import annotations

import datetime
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

# Week days start from Saturday, as in the Iranian calendar.
WEEKDAYS_FA = (
    "Shanbeh",
    "1-Shanbeh",
    "2-Shanbeh",
    "3-Shanbeh",
    "4-Shanbeh",
    "5-Shanbeh",
    "Jom'eh",
)
WEEKDAYS_EN = (
    "Saturday",
    "Sunday",
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
)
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
SOLAR_SEASONS = ("Bahar", "Tabestan", "Pa'eez", "Zemestan")
GREGORIAN_SEASONS = ("Spring", "Summer", "Autumn", "Winter")


def saturday_based_weekday(date: datetime.date) -> int:
    """Returns 0 for Saturday (Shanbeh) up to 6 for Friday (Jom'eh)."""
    return (date.weekday() + 2) % 7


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
    hijri: Optional[int]  # day of the Hijri month, None when it is not known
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
class Snapshot:
    """Everything that is shown for one day."""

    source: str  # "time.ir" or "offline"
    solar: DateInfo
    gregorian: DateInfo
    hijri: Optional[DateInfo]
    days: List[CalendarDay]
    events: List[Event] = field(default_factory=list)
    quote: Optional[Quote] = None
    # Months shown by the calendar, as [month, year] pairs per calendar,
    # e.g. {"solar": [[10, 1405]], "gregorian": [[12, 2026], [1, 2027]]}.
    months: Dict[str, List[List[int]]] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Snapshot":
        hijri = data.get("hijri")
        quote = data.get("quote")
        return cls(
            source=data["source"],
            solar=DateInfo(**data["solar"]),
            gregorian=DateInfo(**data["gregorian"]),
            hijri=DateInfo(**hijri) if hijri else None,
            days=[CalendarDay(**day) for day in data["days"]],
            events=[Event(**event) for event in data.get("events", [])],
            quote=Quote(**quote) if quote else None,
            months={
                name: [list(pair) for pair in pairs]
                for name, pairs in data.get("months", {}).items()
            },
        )
