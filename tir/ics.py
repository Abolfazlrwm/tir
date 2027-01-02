"""Holidays and events as iCalendar files (RFC 5545), for Google Calendar, Outlook or a phone."""

from __future__ import annotations

import contextlib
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


# Reading calendar files (tir events import)

_IRAN = datetime.timezone(datetime.timedelta(hours=3, minutes=30))


@dataclass(frozen=True)
class CalendarEvent:
    """An event of a calendar file."""

    date: datetime.date
    time: str  # "HH:MM" in Iran time, or "" for a whole day
    summary: str
    repeat: str  # "" (once), "yearly", or a rule that tir cannot repeat: "monthly", "weekly", "daily", "other"
    until: datetime.date | None = None  # the last day of a repeating event


def unfold(text: str) -> list[str]:
    """The content lines of a calendar file (RFC 5545, section 3.1)."""
    lines: list[str] = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line[:1] in (" ", "\t") and lines:
            lines[-1] += line[1:]
        else:
            lines.append(line)
    return lines


def unescape(text: str) -> str:
    result = []
    characters = iter(text)
    for character in characters:
        if character == "\\":
            following = next(characters, "")
            result.append("\n" if following in ("n", "N") else following)
        else:
            result.append(character)
    return "".join(result)


def _moment(value: str, parameters: dict[str, str]) -> tuple[datetime.date, str]:
    """The day (and time, in Iran time) of a DTSTART value."""
    value = value.strip()
    if "T" not in value:
        return datetime.datetime.strptime(value[:8], "%Y%m%d").date(), ""
    moment = datetime.datetime.strptime(value[:15], "%Y%m%dT%H%M%S")
    if value.endswith("Z"):
        moment = moment.replace(tzinfo=datetime.timezone.utc).astimezone(_IRAN).replace(tzinfo=None)
    elif "TZID" in parameters:
        try:
            from zoneinfo import ZoneInfo

            zone = ZoneInfo(parameters["TZID"].strip('"'))
            moment = moment.replace(tzinfo=zone).astimezone(_IRAN).replace(tzinfo=None)
        except Exception:  # an unknown zone, or no time zone database: the time as written
            pass
    return moment.date(), f"{moment:%H:%M}"


def _rule(text: str) -> tuple[str, datetime.date | None]:
    """What tir makes of an RRULE: its kind of repetition, and its last day."""
    parts = dict(part.split("=", 1) for part in text.upper().split(";") if "=" in part)
    until: datetime.date | None = None
    if "UNTIL" in parts:
        try:
            until = datetime.datetime.strptime(parts["UNTIL"][:8], "%Y%m%d").date()
        except ValueError:
            until = None
    frequency = parts.get("FREQ", "")
    simple = parts.get("INTERVAL", "1") == "1" and not any(
        key.startswith("BY") and key not in ("BYMONTH", "BYMONTHDAY") for key in parts
    )
    if frequency == "YEARLY" and simple:
        return "yearly", until
    return {"MONTHLY": "monthly", "WEEKLY": "weekly", "DAILY": "daily"}.get(frequency, "other"), until


def _event(fields: dict[str, tuple[dict[str, str], str]]) -> CalendarEvent:
    if "RECURRENCE-ID" in fields:  # a changed occurrence of a repeating event
        raise ValueError("an occurrence")
    if fields.get("STATUS", ({}, ""))[1].strip().upper() == "CANCELLED":
        raise ValueError("cancelled")
    parameters, value = fields["DTSTART"]
    date, clock = _moment(value, parameters)
    summary = " ".join(unescape(fields.get("SUMMARY", ({}, ""))[1]).split()) or "(no title)"
    repeat, until = _rule(fields["RRULE"][1]) if "RRULE" in fields else ("", None)
    return CalendarEvent(date, clock, summary, repeat, until)


def parse(text: str) -> list[CalendarEvent]:
    """The events of a calendar file; those that cannot be read are left out."""
    found: list[CalendarEvent] = []
    fields: dict[str, tuple[dict[str, str], str]] | None = None
    depth = 0  # inside an alarm or another part of an event
    for line in unfold(text):
        upper = line.strip().upper()
        if upper == "BEGIN:VEVENT":
            fields, depth = {}, 0
            continue
        if fields is None:
            continue
        if upper.startswith("BEGIN:"):
            depth += 1
            continue
        if upper.startswith("END:") and depth:
            depth -= 1
            continue
        if upper == "END:VEVENT":
            if "DTSTART" in fields:
                with contextlib.suppress(ValueError, KeyError):
                    found.append(_event(fields))
            fields = None
            continue
        if depth or ":" not in line:
            continue
        head, value = line.split(":", 1)
        name, *rest = head.split(";")
        parameters = {}
        for item in rest:
            key, _, setting = item.partition("=")
            parameters[key.upper()] = setting
        fields.setdefault(name.strip().upper(), (parameters, value))
    return found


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
