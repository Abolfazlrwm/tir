"""Reads today's data from https://www.time.ir.

time.ir is a Next.js application. Each page embeds the data it was rendered from (the
React Server Components payload pushed with ``self.__next_f.push``). This module reads
those JSON objects instead of the page markup, whose CSS class names change with every
deployment of the site.
"""

from __future__ import annotations

import datetime
import json
import re
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from . import __url__, __version__
from .model import CalendarDay, DateInfo, Event, Quote, Snapshot, saturday_based_weekday

URL = "https://www.time.ir/"
USER_AGENT = "tir/{} (+{})".format(__version__, __url__)
TIMEOUT_SECONDS = 15

# time.ir numbers its calendars: 0 = Jalali, 1 = Gregorian, 2 = Hijri.
_CALENDAR_NAMES = {0: "solar", 1: "gregorian", 2: "hijri"}

_PUSH_PATTERN = re.compile(r"self\.__next_f\.push\((\[.*?\])\)\s*;?\s*</script>", re.S)
_REFERENCE_PATTERN = re.compile(r"\$([0-9a-fA-F]+)")
_decoder = json.JSONDecoder()


class TimeIrError(Exception):
    """time.ir could not be used."""


class TimeIrUnavailable(TimeIrError):
    """time.ir could not be reached."""


class TimeIrFormatError(TimeIrError):
    """The page of time.ir does not contain the data in the expected format."""


def fetch_homepage(url: str = URL, timeout: float = TIMEOUT_SECONDS) -> str:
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
            return response.read().decode(charset, errors="replace")
    except urllib.error.HTTPError as error:
        raise TimeIrUnavailable("{} answered HTTP {}".format(url, error.code)) from error
    except urllib.error.URLError as error:
        raise TimeIrUnavailable("could not connect to {} ({})".format(url, error.reason)) from error
    except (OSError, ValueError) as error:
        raise TimeIrUnavailable("could not download {} ({})".format(url, error)) from error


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
            row = re.search(r"(?:^|\n){}:".format(re.escape(reference.group(1))), flight)
            if row:
                resolved, _ = _decoder.raw_decode(flight, row.end())
                return _resolve(flight, resolved, depth + 1)
    return value


def find_value(flight: str, key: str, required: bool = True) -> Any:
    """Returns the JSON value of the first ``"key": value`` pair found in the payload."""
    match = re.search(r'"{}"\s*:\s*'.format(re.escape(key)), flight)
    if not match:
        if required:
            raise TimeIrFormatError("{!r} was not found in the data of the page".format(key))
        return None
    try:
        value, _ = _decoder.raw_decode(flight, match.end())
    except ValueError as error:
        raise TimeIrFormatError("the value of {!r} is not valid JSON".format(key)) from error
    return _resolve(flight, value)


def _date_info(data: Dict[str, Any], weekday: int) -> DateInfo:
    return DateInfo(int(data["year"]), int(data["month"]), int(data["day"]), weekday)


def _calendar_days(calendar: Dict[str, Any]) -> List[CalendarDay]:
    # "base1", "base2" and "base3" tell which calendar "index_in_base1" ... refer to.
    fields = {}
    for position in (1, 2, 3):
        base = int(calendar.get("base{}".format(position), position - 1))
        fields[_CALENDAR_NAMES[base]] = "index_in_base{}".format(position)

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
        raise TimeIrFormatError("the calendar has {} days, not whole weeks".format(len(days)))
    return days


def _events(calendar: Dict[str, Any]) -> List[Event]:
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


def _months(calendar: Dict[str, Any]) -> Dict[str, List[List[int]]]:
    months: Dict[str, List[List[int]]] = {}
    for detail in calendar.get("calendar_detail_list") or []:
        name = _CALENDAR_NAMES.get(detail.get("base"))
        if name:
            months[name] = [
                [int(month["month_index"]), int(month["year"])]
                for month in detail.get("month_list") or []
            ]
    return months


def _quote(data: Any) -> Optional[Quote]:
    if not isinstance(data, dict) or not data.get("text"):
        return None
    author = data.get("author") or {}
    name = " ".join(
        part.strip()
        for part in (author.get("firstname"), author.get("lastname"))
        if isinstance(part, str) and part.strip()
    )
    return Quote(text=" ".join(str(data["text"]).split()), author=name)


def parse_homepage(html: str) -> Snapshot:
    """Reads today's dates, this month's calendar and the quote from the home page."""
    flight = extract_flight_data(html)
    try:
        now = find_value(flight, "currentDateTime")
        calendar = find_value(flight, "defaultCalendar")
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
            days=_calendar_days(calendar),
            events=_events(calendar),
            quote=_quote(find_value(flight, "brainyQuote", required=False)),
            months=_months(calendar),
        )
    except TimeIrFormatError:
        raise
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise TimeIrFormatError("unexpected data format ({!r})".format(error)) from error


def fetch_snapshot(url: str = URL, timeout: float = TIMEOUT_SECONDS) -> Snapshot:
    return parse_homepage(fetch_homepage(url, timeout))
