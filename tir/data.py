"""Where the data comes from: the cache, time.ir, or the offline calendar."""

from __future__ import annotations

import datetime
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any, TypeVar

from . import __issues_url__, cache, jalali, prayer, timeir
from .model import Snapshot, YearCalendar

_Value = TypeVar("_Value")


def _same(value: dict[str, Any]) -> dict[str, Any]:
    return value


class Data:
    """Loads each kind of data once, from the cache of the day or from time.ir.

    When time.ir cannot be used, the offline calendar is used instead and a warning is
    kept in ``warnings``.
    """

    def __init__(self, today: datetime.date, offline: bool = False, refresh: bool = False):
        self.today = today
        self.offline = offline
        self.refresh = refresh
        self.warnings: list[str] = []
        self._unreachable = False
        self._lock = threading.Lock()
        self._snapshot: Snapshot | None = None
        self._years: dict[int, YearCalendar] = {}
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
        try:
            value = fetch()
        except timeir.TimeIrUnavailable as error:
            with self._lock:
                first = not self._unreachable
                self._unreachable = True
            if first:  # one warning, even when two pages were requested at the same time
                self._warn(f"time.ir is not reachable ({error}). Showing the offline calendar.")
            return None
        except timeir.TimeIrFormatError as error:
            self._warn(
                f"Could not read time.ir ({error}). Showing the offline calendar. "
                f"If this keeps happening, please report it: {__issues_url__}"
            )
            return None
        cache.save(name, encode(value), self.today)
        return value

    def snapshot(self) -> Snapshot:
        """Today's dates, this month's calendar and the quote of the day."""
        if self._snapshot is None:
            snapshot = self._load("today", timeir.fetch_snapshot, Snapshot.to_dict, Snapshot.from_dict)
            self._snapshot = snapshot or jalali.offline_snapshot(self.today)
        return self._snapshot

    def year(self, year: int | None = None) -> YearCalendar:
        """A whole year; official data from time.ir for the current year only."""
        year = self.current_year if year is None else year
        if year not in self._years:
            calendar: YearCalendar | None = None
            if year == self.current_year:
                calendar = self._load(f"year-{year}", timeir.fetch_year, YearCalendar.to_dict, YearCalendar.from_dict)
                if calendar is not None and calendar.year != year:
                    calendar = None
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
            self._prayer = self._load("prayer-tehran", timeir.fetch_prayer_times, _same, _same) or {}
        data = self._prayer
        if not data:
            return None
        solar = jalali.from_gregorian(self.today)
        if tuple(data.get("date") or ()) != solar:
            return None
        return prayer.PrayerTimes(place="Tehran", date=self.today, times=dict(data["times"]), source="time.ir")
