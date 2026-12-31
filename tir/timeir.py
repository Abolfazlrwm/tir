"""Reads the data of https://www.time.ir.

time.ir is a Next.js application. Each page embeds the data it was rendered from (the
React Server Components payload pushed with ``self.__next_f.push``). This module reads
those JSON objects instead of the page markup, whose CSS class names change with every
deployment of the site. Three pages are used:

* ``/``: today's dates, this month's calendar and the quote of the day
* ``/event-year``: the twelve months of this year with their holidays and events
* ``/prayer-time``: today's official prayer times of Tehran
"""

from __future__ import annotations

import datetime
import functools
import html
import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any, TypeVar

from . import __url__, __version__
from .model import CalendarDay, DateInfo, Event, MonthCalendar, Quote, Snapshot, YearCalendar, saturday_based_weekday

BASE_URL = "https://www.time.ir/"
HOME_PAGE = ""
YEAR_PAGE = "event-year"
PRAYER_PAGE = "prayer-time"
USER_AGENT = f"tir/{__version__} (+{__url__})"
TIMEOUT_SECONDS = 15

# time.ir numbers its calendars: 0 = Jalali, 1 = Gregorian, 2 = Hijri.
_CALENDAR_NAMES = {0: "solar", 1: "gregorian", 2: "hijri"}

_PUSH_PATTERN = re.compile(r"self\.__next_f\.push\((\[.*?\])\)\s*;?\s*</script>", re.S)
_REFERENCE_PATTERN = re.compile(r"\$([0-9a-fA-F]+)")
_TIME_PATTERN = re.compile(r"^\d{1,2}:\d{2}$")
_PARAGRAPH_PATTERN = re.compile(r"</p\s*>\s*<p[^>]*>|<br\s*/?>", re.I)
_TAG_PATTERN = re.compile(r"<[^>]+>")
_decoder = json.JSONDecoder()
_Result = TypeVar("_Result")


class TimeIrError(Exception):
    """time.ir could not be used."""


class TimeIrUnavailable(TimeIrError):
    """time.ir could not be reached."""


class TimeIrFormatError(TimeIrError):
    """A page of time.ir does not contain its data in the expected format."""


def fetch_page(page: str = HOME_PAGE, timeout: float = TIMEOUT_SECONDS) -> str:
    url = BASE_URL + page
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "fa,en;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            return str(response.read().decode(charset, errors="replace"))
    except urllib.error.HTTPError as error:
        raise TimeIrUnavailable(f"{url} answered HTTP {error.code}") from error
    except urllib.error.URLError as error:
        raise TimeIrUnavailable(f"could not connect to {url} ({error.reason})") from error
    except (OSError, ValueError) as error:
        raise TimeIrUnavailable(f"could not download {url} ({error})") from error


def fetch_homepage(timeout: float = TIMEOUT_SECONDS) -> str:
    return fetch_page(HOME_PAGE, timeout)


def extract_flight_data(html: str) -> str:
    """Returns the React Server Components payload embedded in a Next.js page."""
    parts = []
    for chunk in _PUSH_PATTERN.findall(html):
        try:
            item = json.loads(chunk)
        except ValueError:
            continue
        if isinstance(item, list) and len(item) > 1 and isinstance(item[1], str):
            parts.append(item[1])
    if not parts:
        raise TimeIrFormatError("the page does not contain the embedded data of a Next.js page")
    return "".join(parts)


def _resolve(flight: str, value: Any, depth: int = 0) -> Any:
    """Follows a "$<id>" reference of the payload to the row that holds the value."""
    if isinstance(value, str) and depth < 8:
        reference = _REFERENCE_PATTERN.fullmatch(value)
        if reference:
            row = re.search(rf"(?:^|\n){re.escape(reference.group(1))}:", flight)
            if row:
                resolved, _ = _decoder.raw_decode(flight, row.end())
                return _resolve(flight, resolved, depth + 1)
    return value


def find_value(flight: str, key: str, required: bool = True) -> Any:
    """Returns the JSON value of the first ``"key": value`` pair found in the payload."""
    match = re.search(rf'"{re.escape(key)}"\s*:\s*', flight)
    if not match:
        if required:
            raise TimeIrFormatError(f"{key!r} was not found in the data of the page")
        return None
    try:
        value, _ = _decoder.raw_decode(flight, match.end())
    except ValueError as error:
        raise TimeIrFormatError(f"the value of {key!r} is not valid JSON") from error
    return _resolve(flight, value)


def _date_info(data: dict[str, Any], weekday: int) -> DateInfo:
    return DateInfo(int(data["year"]), int(data["month"]), int(data["day"]), weekday)


def _base_fields(calendar: dict[str, Any]) -> dict[str, str]:
    """Which ``index_in_baseN`` field holds the day of each calendar."""
    fields = {}
    for position in (1, 2, 3):
        base = int(calendar.get(f"base{position}", position - 1))
        fields[_CALENDAR_NAMES[base]] = f"index_in_base{position}"
    return fields


def _calendar_days(calendar: dict[str, Any]) -> list[CalendarDay]:
    fields = _base_fields(calendar)
    days = []
    for item in calendar["day_list"]:
        hijri = item.get(fields["hijri"])
        days.append(
            CalendarDay(
                solar=int(item[fields["solar"]]),
                gregorian=int(item[fields["gregorian"]]),
                hijri=int(hijri) if hijri is not None else None,
                in_month=bool(item.get("enabled", True)),
                is_today=bool(item.get("is_today")),
                is_holiday=bool(item.get("is_holiday")),
                is_weekend=bool(item.get("is_weekend")),
            )
        )
    if len(days) < 28 or len(days) % 7:
        raise TimeIrFormatError(f"a calendar has {len(days)} days, not whole weeks")
    return days


def _events(calendar: dict[str, Any]) -> list[Event]:
    events = []
    for item in calendar.get("event_list") or []:
        events.append(
            Event(
                month=int(item["jalali_month"]),
                day=int(item["jalali_day"]),
                title=" ".join(str(item["title"]).split()),
                is_holiday=bool(item.get("is_holiday")),
                date_string=str(item.get("date_string") or ""),
            )
        )
    return events


def _months(calendar: dict[str, Any]) -> dict[str, list[list[int]]]:
    months: dict[str, list[list[int]]] = {}
    for detail in calendar.get("calendar_detail_list") or []:
        name = _CALENDAR_NAMES.get(detail.get("base"))
        if name:
            months[name] = [[int(month["month_index"]), int(month["year"])] for month in detail.get("month_list") or []]
    return months


def _month_calendar(calendar: dict[str, Any]) -> MonthCalendar:
    return MonthCalendar(
        year=int(calendar["year"]),
        month=int(calendar["month"]),
        days=_calendar_days(calendar),
        events=_events(calendar),
        months=_months(calendar),
        source="time.ir",
    )


def clean_text(text: str) -> str:
    """Plain text from the HTML of a quote: paragraphs become lines, tags are removed."""
    text = _TAG_PATTERN.sub(" ", _PARAGRAPH_PATTERN.sub("\n", text))
    lines = (" ".join(html.unescape(line).split()) for line in text.split("\n"))
    return "\n".join(line for line in lines if line)


def _quote(data: Any) -> Quote | None:
    if not isinstance(data, dict) or not data.get("text"):
        return None
    text = clean_text(str(data["text"]))
    if not text:
        return None
    author = data.get("author") or {}
    name = " ".join(
        part.strip()
        for part in (author.get("firstname"), author.get("lastname"))
        if isinstance(part, str) and part.strip()
    )
    if not any(character.isalpha() for character in name):
        name = ""  # time.ir uses ". ..." for unknown authors
    return Quote(text=text, author=name)


def _format_errors(function: Callable[..., _Result]) -> Callable[..., _Result]:
    """Turns unexpected data into TimeIrFormatError."""

    @functools.wraps(function)
    def wrapper(*args: Any, **kwargs: Any) -> _Result:
        try:
            return function(*args, **kwargs)
        except TimeIrFormatError:
            raise
        except (KeyError, IndexError, TypeError, ValueError, AttributeError) as error:
            raise TimeIrFormatError(f"unexpected data format ({error!r})") from error

    return wrapper


@_format_errors
def parse_homepage(html: str) -> Snapshot:
    """Reads today's dates, this month's calendar and the quote from the home page."""
    flight = extract_flight_data(html)
    now = find_value(flight, "currentDateTime")
    gregorian = now["gregorian"]
    weekday = saturday_based_weekday(
        datetime.date(int(gregorian["year"]), int(gregorian["month"]), int(gregorian["day"]))
    )
    hijri = now.get("hijri")
    return Snapshot(
        source="time.ir",
        solar=_date_info(now["jalali"], weekday),
        gregorian=_date_info(gregorian, weekday),
        hijri=_date_info(hijri, weekday) if hijri else None,
        calendar=_month_calendar(find_value(flight, "defaultCalendar")),
        quote=_quote(find_value(flight, "brainyQuote", required=False)),
    )


def _hijri_days(raw_months: list[dict[str, Any]], expected_days: int) -> list[list[int]]:
    """The official Hijri date of every day of the year.

    The calendars only give the day of the Hijri month, so the month and the year are
    followed from a date known from the events, and checked against all events.
    Returns an empty list when they do not agree.
    """
    walk: list[tuple[int, int, int]] = []  # (Jalali month, Jalali day, Hijri day)
    anchors: dict[tuple[int, int], tuple[int, int, int]] = {}
    try:
        for raw in raw_months:
            fields = _base_fields(raw)
            month = int(raw["month"])
            for item in raw["day_list"]:
                if item.get("enabled"):
                    walk.append((month, int(item[fields["solar"]]), int(item[fields["hijri"]])))
            for event in raw.get("event_list") or []:
                if all(event.get(key) for key in ("hijri_year", "hijri_month", "hijri_day")):
                    anchors[(int(event["jalali_month"]), int(event["jalali_day"]))] = (
                        int(event["hijri_year"]),
                        int(event["hijri_month"]),
                        int(event["hijri_day"]),
                    )
    except (KeyError, TypeError, ValueError):
        return []
    if len(walk) != expected_days or not anchors:
        return []
    start = next((index for index, (month, day, _) in enumerate(walk) if (month, day) in anchors), None)
    if start is None:
        return []

    dates: list[list[int] | None] = [None] * len(walk)
    hijri_year, hijri_month, hijri_day = anchors[walk[start][:2]]
    dates[start] = [hijri_year, hijri_month, hijri_day]
    year, month = hijri_year, hijri_month
    for index in range(start + 1, len(walk)):  # forwards
        if walk[index][2] < walk[index - 1][2]:
            month, year = (1, year + 1) if month == 12 else (month + 1, year)
        dates[index] = [year, month, walk[index][2]]
    year, month = hijri_year, hijri_month
    for index in range(start - 1, -1, -1):  # backwards
        if walk[index][2] > walk[index + 1][2]:
            month, year = (12, year - 1) if month == 1 else (month - 1, year)
        dates[index] = [year, month, walk[index][2]]

    by_day = {(walk[index][0], walk[index][1]): dates[index] for index in range(len(walk))}
    for key, expected in anchors.items():
        if by_day.get(key) != list(expected):
            return []
    return [date for date in dates if date is not None]


@_format_errors
def parse_year_page(html: str) -> YearCalendar:
    """Reads the twelve months of this year from the page of the yearly calendar."""
    flight = extract_flight_data(html)
    raw_months = find_value(flight, "defaultYearlyCalendar")
    if not isinstance(raw_months, list) or len(raw_months) != 12:
        raise TimeIrFormatError("the yearly calendar does not have 12 months")
    months = [_month_calendar(raw) for raw in raw_months]
    year = months[0].year
    if [month.month for month in months] != list(range(1, 13)) or any(m.year != year for m in months):
        raise TimeIrFormatError("the yearly calendar does not have the months of one year in order")
    expected_days = sum(len(month.in_month_days()) for month in months)
    return YearCalendar(
        year=year,
        months=months,
        hijri_days=_hijri_days(raw_months, expected_days),
        source="time.ir",
    )


@_format_errors
def parse_prayer_page(html: str) -> dict[str, Any]:
    """Reads today's official prayer times of the default city (Tehran)."""
    flight = extract_flight_data(html)
    data = find_value(flight, "defaultEphemeris")
    times = {
        "fajr": data["azan_morning"],
        "sunrise": data["sunrise"],
        "dhuhr": data["azan_noon"],
        "sunset": data["sunset"],
        "maghrib": data["azan_night"],
        "midnight": data["mid_night"],
    }
    for name, value in times.items():
        if not isinstance(value, str) or not _TIME_PATTERN.match(value):
            raise TimeIrFormatError(f"unexpected {name} time {value!r}")
    return {
        "city_id": data.get("city_id"),
        "city": str(data.get("city_title") or ""),
        "date": [int(data["year"]), int(data["month"]), int(data["day"])],
        "times": times,
    }


def fetch_snapshot(timeout: float = TIMEOUT_SECONDS) -> Snapshot:
    return parse_homepage(fetch_page(HOME_PAGE, timeout))


def fetch_year(timeout: float = TIMEOUT_SECONDS) -> YearCalendar:
    return parse_year_page(fetch_page(YEAR_PAGE, timeout))


def fetch_prayer_times(timeout: float = TIMEOUT_SECONDS) -> dict[str, Any]:
    return parse_prayer_page(fetch_page(PRAYER_PAGE, timeout))
