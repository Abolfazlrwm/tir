"""Official holidays: their English names, the holidays of a year and the next holiday."""

from __future__ import annotations

import datetime
from collections.abc import Sequence
from dataclasses import dataclass, field

from . import jalali
from .model import Event, YearCalendar

# Words of the Persian titles of the recurring official holidays, with English names.
# The first rule whose words are all in a title names it.
_ENGLISH_NAMES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("نوروز",), "Nowruz"),
    (("تعطیل", "فطر"), "Eid al-Fitr holiday"),
    (("فطر",), "Eid al-Fitr"),
    (("جمهوری اسلامی",), "Islamic Republic Day"),
    (("سیزده",), "Sizdah Bedar"),
    (("طبیعت",), "Nature Day"),
    (("میلاد رسول",), "Birth of the Prophet"),
    (("ولادت رسول",), "Birth of the Prophet"),
    (("رحلت", "رسول"), "Demise of the Prophet and Imam Hasan"),
    (("حسن عسکری",), "Martyrdom of Imam Hasan Askari"),
    (("جعفر صادق",), "Martyrdom of Imam Sadiq"),
    (("قربان",), "Eid al-Adha"),
    (("غدیر",), "Eid al-Ghadir"),
    (("امام خمینی",), "Demise of Imam Khomeini"),
    (("خرداد",), "15 Khordad Uprising"),
    (("تاسوعا",), "Tasua"),
    (("عاشورا",), "Ashura"),
    (("اربعین",), "Arbaeen"),
    (("امام رضا",), "Martyrdom of Imam Reza"),
    (("فاطمه",), "Martyrdom of Fatimah"),
    (("ولادت امام علی",), "Birth of Imam Ali"),
    (("مبعث",), "Mab'ath"),
    (("شعبان",), "Birth of Imam Mahdi"),
    (("پیروزی", "انقلاب"), "Revolution Day"),
    (("شهادت حضرت علی",), "Martyrdom of Imam Ali"),
    (("نفت",), "Oil Nationalization Day"),
)


def english_name(title: str) -> str | None:
    """The English name of an official holiday, or None when it is not a known one."""
    for words, name in _ENGLISH_NAMES:
        if all(word in title for word in words):
            return name
    return None


@dataclass(frozen=True)
class Holiday:
    """An official holiday (Fridays are not listed)."""

    year: int
    month: int
    day: int
    titles: list[str] = field(default_factory=list)  # Persian titles from time.ir

    @property
    def date(self) -> datetime.date:
        return jalali.to_gregorian(self.year, self.month, self.day)

    def label(self, persian: bool = False) -> str:
        """The names of the occasions of the day."""
        if persian:
            return " / ".join(self.titles)
        names: list[str] = []
        unknown = 0
        for title in self.titles:
            name = english_name(title)
            if name is None:
                unknown += 1
            elif name not in names:
                names.append(name)
        if not names:
            return " / ".join(self.titles)
        text = " / ".join(names)
        return text + f" (+{unknown})" if unknown else text


def _titles(events: Sequence[Event], month: int, day: int) -> list[str]:
    holidays = [event.title for event in events if (event.month, event.day) == (month, day) and event.is_holiday]
    return holidays or [event.title for event in events if (event.month, event.day) == (month, day)]


def official_holidays(year: YearCalendar) -> list[Holiday]:
    """The official holidays of the year, in order."""
    holidays = []
    for calendar in year.months:
        for day in calendar.in_month_days():
            if day.is_holiday:
                holidays.append(
                    Holiday(year.year, calendar.month, day.solar, _titles(calendar.events, calendar.month, day.solar))
                )
    return holidays


def next_holiday(year: YearCalendar, today: datetime.date) -> Holiday | None:
    """The first official holiday after today, looking into next year when needed."""
    for holiday in official_holidays(year):
        if holiday.date > today:
            return holiday
    if year.year < jalali.MAX_YEAR:
        following = official_holidays(jalali.year_calendar(year.year + 1))
        return following[0] if following else None
    return None
