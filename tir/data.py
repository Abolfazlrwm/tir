"""Where the data comes from: the cache, time.ir, or the offline calendar."""

from __future__ import annotations

import datetime
import threading
from collections.abc import Callable
from typing import Any, TypeVar

from . import __issues_url__, cache, jalali, prayer
from .model import DateInfo, Snapshot, YearCalendar

_Value = TypeVar("_Value")


def _same(value: dict[str, Any]) -> dict[str, Any]:
    return value


def _timeir() -> Any:
    # The reader of time.ir needs the network modules of Python, which take a while to load:
    # they are loaded only when a page has to be downloaded.
    from . import timeir

    return timeir


def saved_year(year: int, today: datetime.date) -> tuple[datetime.date, YearCalendar] | None:
    """The calendar of time.ir for a year as saved on an earlier day, with today marked, or None."""
    found = cache.load_saved(f"year-{year}")
    if found is None:
        return None
    saved, value = found
    try:
        calendar = YearCalendar.from_dict(value)
    except (KeyError, TypeError, ValueError):
        return None
    if calendar.year != year or calendar.source != "time.ir":
        return None
    return saved, calendar.with_today(jalali.from_gregorian(today))


def saved_snapshot(year: YearCalendar, today: datetime.date) -> Snapshot:
    """Today's dates and month, taken from the calendar of time.ir for this year."""
    solar = jalali.date_info(today)
    hijri = year.hijri_date(solar.month, solar.day)
    return Snapshot(
        source=year.source,
        solar=solar,
        gregorian=DateInfo(today.year, today.month, today.day, solar.weekday),
        hijri=DateInfo(hijri[0], hijri[1], hijri[2], solar.weekday) if hijri else None,
        calendar=year.month(solar.month),
        quote=None,
    )


class Data:
    """Loads each kind of data once, from the cache of the day or from time.ir.

    When time.ir cannot be used, the calendar of this year saved on an earlier day is used,
    or else the offline calendar, and a warning is kept in ``warnings``.
    """

    def __init__(self, today: datetime.date, offline: bool = False, refresh: bool = False):
        self.today = today
        self.offline = offline
        self.refresh = refresh
        self.warnings: list[str] = []
        self._unreachable = False
        self._problem = ""
        self._lock = threading.Lock()
        self._snapshot: Snapshot | None = None
        self._years: dict[int, YearCalendar] = {}
        self._saved: tuple[datetime.date, YearCalendar] | None = None
        self._saved_checked = False
        self._prayer: dict[str, Any] | None = None

    @property
    def current_year(self) -> int:
        return jalali.from_gregorian(self.today)[0]

    def warn(self, message: str) -> None:
        """Keeps a warning to show (once)."""
        self._warn(message)

    def _warn(self, message: str) -> None:
        with self._lock:
            if message not in self.warnings:
                self.warnings.append(message)

    def _load(
        self,
        name: str,
        fetch: Callable[[], _Value],
        encode: Callable[[_Value], dict[str, Any]],
        decode: Callable[[dict[str, Any]], _Value],
    ) -> _Value | None:
        if self.offline:
            return None
        if not self.refresh:
            cached = cache.load(name, self.today)
            if cached is not None:
                try:
                    return decode(cached)
                except (KeyError, TypeError, ValueError):
                    pass
        if self._unreachable:
            return None
        timeir = _timeir()
        try:
            value = fetch()
        except timeir.TimeIrUnavailable as error:
            with self._lock:
                self._unreachable = True
                self._problem = self._problem or f"time.ir is not reachable ({error})"
            return None
        except timeir.TimeIrFormatError as error:
            self._warn(
                f"Could not read time.ir ({error}). Showing the offline calendar. "
                f"If this keeps happening, please report it: {__issues_url__}"
            )
            return None
        cache.save(name, encode(value), self.today)
        return value

    def _saved_year(self) -> tuple[datetime.date, YearCalendar] | None:
        """This year's calendar of time.ir saved on an earlier day, when time.ir is not reachable."""
        if not self._saved_checked:
            self._saved_checked = True
            self._saved = saved_year(self.current_year, self.today) if self._unreachable else None
        return self._saved

    def _fall_back(self) -> YearCalendar | None:
        saved = self._saved_year()
        if saved is not None:
            self._warn(f"{self._problem}. Showing the calendar of time.ir saved on {saved[0]:%d %b %Y}.")
            return saved[1]
        if self._unreachable:
            self._warn(f"{self._problem}. Showing the offline calendar.")
        return None

    def snapshot(self) -> Snapshot:
        """Today's dates, this month's calendar and the quote of the day."""
        if self._snapshot is None:
            snapshot = self._load("today", lambda: _timeir().fetch_snapshot(), Snapshot.to_dict, Snapshot.from_dict)
            if snapshot is None:
                saved = self._fall_back()
                if saved is not None:
                    snapshot = saved_snapshot(saved, self.today)
            self._snapshot = snapshot or jalali.offline_snapshot(self.today)
        return self._snapshot

    def year(self, year: int | None = None) -> YearCalendar:
        """A whole year; official data from time.ir for the current year only."""
        year = self.current_year if year is None else year
        if year not in self._years:
            calendar: YearCalendar | None = None
            if year == self.current_year:
                calendar = self._load(
                    f"year-{year}", lambda: _timeir().fetch_year(), YearCalendar.to_dict, YearCalendar.from_dict
                )
                if calendar is not None and calendar.year != year:
                    calendar = None
                if calendar is None:
                    calendar = self._fall_back()
            self._years[year] = calendar or jalali.year_calendar(year, self.today)
        return self._years[year]

    def prefetch(self, snapshot: bool = True, year: bool = True, prayer_times: bool = False) -> None:
        """Loads today's data, this year's calendar and Tehran's prayer times at the same time."""
        jobs: list[Callable[[], Any]] = []
        if snapshot:
            jobs.append(self.snapshot)
        if year:
            jobs.append(self.year)
        if prayer_times:
            jobs.append(self.official_prayer_times)
        if len(jobs) < 2 or self.offline:
            for job in jobs:
                job()
            return
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=len(jobs)) as executor:
            for future in [executor.submit(job) for job in jobs]:
                future.result()

    def prayer_times(self, city: prayer.City, date: datetime.date | None = None) -> prayer.PrayerTimes:
        """The prayer times of a city: the official ones of time.ir for Tehran today, or computed."""
        date = date or self.today
        if city.key == prayer.DEFAULT_CITY and date == self.today:
            official = self.official_prayer_times()
            if official is not None:
                return official
        return prayer.compute(city, date)

    def official_prayer_times(self) -> prayer.PrayerTimes | None:
        """Today's official prayer times of Tehran from time.ir, or None."""
        if self._prayer is None:
            self._prayer = self._load("prayer-tehran", lambda: _timeir().fetch_prayer_times(), _same, _same) or {}
        return official_times(self._prayer, self.today)


def official_times(data: dict[str, Any] | None, today: datetime.date) -> prayer.PrayerTimes | None:
    """The official prayer times of Tehran saved from time.ir, when they are today's."""
    if not data:
        return None
    if tuple(data.get("date") or ()) != jalali.from_gregorian(today):
        return None
    try:
        return prayer.PrayerTimes(place="Tehran", date=today, times=dict(data["times"]), source="time.ir")
    except (KeyError, TypeError, ValueError):
        return None
