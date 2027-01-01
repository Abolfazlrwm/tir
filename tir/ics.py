"""The official holidays as an iCalendar file (RFC 5545), for Google Calendar, Outlook or a phone."""

from __future__ import annotations

import datetime
from collections.abc import Sequence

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


def calendar(
    holidays: Sequence[Holiday], year: int, persian: bool = False, stamp: datetime.datetime | None = None
) -> str:
    """The holidays as an iCalendar document; lines end with CRLF as the standard asks."""
    stamp = stamp or datetime.datetime.now(datetime.timezone.utc)
    name = f"تعطیلات رسمی {year}" if persian else f"Iran official holidays {year}"
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODUCT}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{escape(name)}",
        "X-WR-TIMEZONE:Asia/Tehran",
    ]
    for holiday in holidays:
        date = holiday.date
        jalali_date = f"{holiday.day} {SOLAR_MONTHS[holiday.month - 1]} {holiday.year}"
        description = "\n".join([jalali_date, *holiday.titles])
        lines += [
            "BEGIN:VEVENT",
            f"UID:tir-{holiday.year}-{holiday.month:02d}-{holiday.day:02d}@abolfazlrwm.github.io",
            f"DTSTAMP:{stamp.astimezone(datetime.timezone.utc):%Y%m%dT%H%M%SZ}",
            f"DTSTART;VALUE=DATE:{date:%Y%m%d}",
            f"DTEND;VALUE=DATE:{date + datetime.timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{escape(holiday.label(persian))}",
            f"DESCRIPTION:{escape(description)}",
            "CATEGORIES:Holidays",
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "".join(part + "\r\n" for line in lines for part in fold(line))
