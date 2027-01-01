"""Holidays and events as iCalendar files (RFC 5545), for Google Calendar, Outlook or a phone."""

from __future__ import annotations

import datetime
import zlib
from collections.abc import Sequence
from dataclasses import dataclass

from . import jalali
from .holidays import Holiday
from .model import SOLAR_MONTHS

PRODUCT = "-//Abolfazlrwm//tir//EN"
_MAX_OCTETS = 75


def escape(text: str) -> str:
    """Escapes a text value: backslashes, semicolons, commas and new lines."""
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def fold(line: str) -> list[str]:
    """Splits a content line into lines of at most 75 octets, without splitting a character."""
    parts: list[str] = []
    current = ""
    limit = _MAX_OCTETS
    for character in line:
        if len((current + character).encode("utf-8")) > limit:
            parts.append(current)
            current = ""
            limit = _MAX_OCTETS - 1  # continuation lines start with a space
        current += character
    parts.append(current)
    return [parts[0]] + [" " + part for part in parts[1:]]


@dataclass(frozen=True)
class Entry:
    """A whole-day event of a calendar file."""

    date: datetime.date
    uid: str
    summary: str
    description: str
    category: str


def document(name: str, entries: Sequence[Entry], stamp: datetime.datetime | None = None) -> str:
    """An iCalendar document; lines end with CRLF as the standard asks."""
    stamp = stamp or datetime.datetime.now(datetime.timezone.utc)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODUCT}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{escape(name)}",
        "X-WR-TIMEZONE:Asia/Tehran",
    ]
    for entry in entries:
        lines += [
            "BEGIN:VEVENT",
            f"UID:{entry.uid}@abolfazlrwm.github.io",
            f"DTSTAMP:{stamp.astimezone(datetime.timezone.utc):%Y%m%dT%H%M%SZ}",
            f"DTSTART;VALUE=DATE:{entry.date:%Y%m%d}",
            f"DTEND;VALUE=DATE:{entry.date + datetime.timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{escape(entry.summary)}",
            f"DESCRIPTION:{escape(entry.description)}",
            f"CATEGORIES:{entry.category}",
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "".join(part + "\r\n" for line in lines for part in fold(line))


def _jalali_text(date: datetime.date) -> str:
    year, month, day = jalali.from_gregorian(date)
    return f"{day} {SOLAR_MONTHS[month - 1]} {year}"


def calendar(
    holidays: Sequence[Holiday], year: int, persian: bool = False, stamp: datetime.datetime | None = None
) -> str:
    """The official holidays of a year as an iCalendar document."""
    name = f"تعطیلات رسمی {year}" if persian else f"Iran official holidays {year}"
    entries = [
        Entry(
            date=holiday.date,
            uid=f"tir-{holiday.year}-{holiday.month:02d}-{holiday.day:02d}",
            summary=holiday.label(persian),
            description="\n".join([_jalali_text(holiday.date), *holiday.titles]),
            category="Holidays",
        )
        for holiday in holidays
    ]
    return document(name, entries, stamp)


def events_calendar(items: Sequence[tuple[datetime.date, str]], stamp: datetime.datetime | None = None) -> str:
    """Your events, as (day, title) pairs, as an iCalendar document."""
    entries = [
        Entry(
            date=date,
            uid=f"tir-event-{date:%Y%m%d}-{zlib.crc32(title.encode('utf-8')):08x}",
            summary=title,
            description=_jalali_text(date),
            category="Personal",
        )
        for date, title in items
    ]
    return document("tir events", entries, stamp)
