"""Your own events: birthdays, anniversaries, rent days and appointments.

They are kept in a text file, one event per line, that ``tir events add`` writes and that
can be edited by hand::

    1405/11/03 Dentist at 16:30     once, on 3 Bahman 1405 (Jalali)
    2027-02-14 Flight to Rome       once, on a Gregorian date (years after 1700)
    yearly 05/12 Sara's birthday    every year on 12 Mordad
    yearly 1370/05/12 Ali           every year; the years since 1370 are shown
    monthly 1 Rent                  on the 1st of every Jalali month
    yearly g:12/25 Christmas        "g:" for a date of the Gregorian calendar
"""

from __future__ import annotations

import datetime
import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

from . import config, jalali

TYPE_CHECKING = False
if TYPE_CHECKING:
    from .ics import CalendarEvent

HEADER = """\
# Events of tir: one per line, as DATE TITLE. `tir events add` writes here too.
#   1405/11/03 Dentist at 16:30     once, on 3 Bahman 1405 (Jalali)
#   2027-02-14 Flight to Rome       once, on a Gregorian date (years after 1700)
#   yearly 05/12 Sara's birthday    every year on 12 Mordad
#   yearly 1370/05/12 Ali           every year; the years since 1370 are shown
#   monthly 1 Rent                  on the 1st of every Jalali month
#   yearly g:12/25 Christmas        "g:" for a date of the Gregorian calendar
"""

_LINE = re.compile(
    r"(?:(?P<repeat>yearly|monthly|once)\s+)?(?P<gregorian>g:)?"
    r"(?P<date>\d{3,4}[/.\-]\d{1,2}[/.\-]\d{1,2}|\d{1,2}[/.\-]\d{1,2}|\d{1,2})\s+(?P<title>\S.*)",
    re.I,
)
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def _gregorian_month_length(year: int, month: int) -> int:
    following = datetime.date(year + 1, 1, 1) if month == 12 else datetime.date(year, month + 1, 1)
    return (following - datetime.date(year, month, 1)).days


@dataclass(frozen=True)
class Reminder:
    """One event of the file."""

    title: str
    repeat: str  # "once", "yearly" or "monthly"
    gregorian: bool  # the date is of the Gregorian calendar
    month: int  # 0 for monthly events
    day: int
    year: int | None = None  # once: its year; yearly: the first year, when it is known

    def line(self) -> str:
        """The event as a line of the file."""
        prefix = "g:" if self.gregorian and self.year is None else ""
        separator = "-" if self.gregorian else "/"
        if self.repeat == "monthly":
            date = str(self.day)
        elif self.year is not None:
            date = f"{self.year}{separator}{self.month:02d}{separator}{self.day:02d}"
        else:
            date = f"{self.month:02d}{separator}{self.day:02d}"
        keyword = "" if self.repeat == "once" else self.repeat + " "
        return f"{keyword}{prefix}{date} {self.title}"

    def _on_month(self, year: int, month: int) -> datetime.date | None:
        """The date of the event in a month of its calendar; the 31st falls on the last day."""
        try:
            if self.gregorian:
                return datetime.date(year, month, min(self.day, _gregorian_month_length(year, month)))
            return jalali.to_gregorian(year, month, min(self.day, jalali.month_length(year, month)))
        except ValueError:  # outside the calendar
            return None

    def dates(self, start: datetime.date, end: datetime.date) -> Iterator[datetime.date]:
        """The days of the event from ``start`` to ``end`` (both included), in order."""
        if self.repeat == "once":
            date = self._on_month(self.year or 0, self.month)
            if date is not None and start <= date <= end:
                yield date
            return
        if self.gregorian:
            year, month = start.year, start.month
        else:
            year, month, _ = jalali.from_gregorian(start)
        if self.repeat == "yearly":
            month = self.month
        while True:
            date = self._on_month(year, month)
            if date is None or date > end:
                return
            if date >= start and (self.year is None or year >= self.year):
                yield date
            if self.repeat == "yearly":
                year += 1
            else:
                year, month = (year + 1, 1) if month == 12 else (year, month + 1)

    def next_date(self, today: datetime.date) -> datetime.date | None:
        """The first day of the event from today on, or None."""
        if self.repeat == "once":
            date = self._on_month(self.year or 0, self.month)
            return date if date is not None and date >= today else None
        return next(self.dates(today, today + datetime.timedelta(days=800)), None)

    def label(self, date: datetime.date) -> str:
        """The title, with the count of years of a yearly event that has a first year."""
        if self.repeat == "yearly" and self.year is not None:
            if self.gregorian:
                count = date.year - self.year
            else:
                count = jalali.from_gregorian(date)[0] - self.year
            if count > 0:
                return f"{self.title} ({count})"
        return self.title


def parse_line(text: str) -> Reminder:
    """Reads a line of the events file; raises ValueError when it is wrong."""
    match = _LINE.fullmatch(text.strip().translate(_DIGITS))
    if not match:
        raise ValueError("expected DATE TITLE, e.g. 1405/11/03 Dentist, yearly 05/12 Sara or monthly 1 Rent")
    repeat = (match["repeat"] or "").lower()
    parts = [int(part) for part in re.split(r"[/.\-]", match["date"])]
    title = match["title"].strip()
    marked_gregorian = bool(match["gregorian"])
    year: int | None = None
    if len(parts) == 3:
        year, month, day = parts
        gregorian = year >= 1700
        if marked_gregorian and not gregorian:
            raise ValueError(f"{year} is a Jalali year; g: is for Gregorian dates")
        repeat = repeat or "once"
        if repeat == "monthly":
            month = 0
    elif len(parts) == 2:
        month, day = parts
        gregorian = marked_gregorian
        repeat = repeat or "yearly"
        if repeat != "yearly":
            raise ValueError(f"a {repeat} event needs {'a full date' if repeat == 'once' else 'a day number'}")
    else:
        (day,) = parts
        month = 0
        gregorian = marked_gregorian
        if repeat != "monthly":
            raise ValueError('a day number alone needs "monthly", e.g. monthly 1 Rent')
    if repeat == "monthly":
        year = None
    if not 1 <= day <= 31 or (repeat != "monthly" and not 1 <= month <= 12):
        raise ValueError(f"{match['date']} is not a valid date")
    if not gregorian and repeat == "yearly" and day > (31 if month <= 6 else 30):
        raise ValueError(f"{month:02d}/{day:02d} is not a valid Jalali date")
    reminder = Reminder(title, repeat, gregorian, month, day, year)
    if year is not None:  # a full date must exist
        try:
            if gregorian:
                datetime.date(year, month, day)
            else:
                jalali.to_gregorian(year, month, day)
        except ValueError:
            raise ValueError(f"{match['date']} is not a valid date") from None
    return reminder


def events_file() -> Path:
    return config.config_dir() / "events.txt"


def _lines(path: Path) -> list[str]:
    try:
        return path.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        return []


def _is_event(line: str) -> bool:
    return bool(line.strip()) and not line.lstrip().startswith("#")


def load(path: Path | None = None) -> tuple[list[Reminder], list[str]]:
    """The events of the file, and a message for each line that could not be read."""
    reminders: list[Reminder] = []
    problems: list[str] = []
    for number, line in enumerate(_lines(path or events_file()), start=1):
        if not _is_event(line):
            continue
        try:
            reminders.append(parse_line(line))
        except ValueError as error:
            problems.append(f"line {number}: {error}")
    return reminders, problems


def add(reminder: Reminder, path: Path | None = None) -> Path:
    """Appends an event to the file, creating it with a short guide."""
    path = path or events_file()
    lines = _lines(path) or HEADER.rstrip("\n").splitlines()
    lines.append(reminder.line())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def remove(which: str, path: Path | None = None) -> Reminder:
    """Removes the event with this number (as ``tir events`` shows) or whose title has this text."""
    path = path or events_file()
    lines = _lines(path)
    indexes = [index for index, line in enumerate(lines) if _is_event(line)]
    wanted = which.strip().translate(_DIGITS)
    if wanted.isdigit():
        number = int(wanted)
        if not 1 <= number <= len(indexes):
            raise LookupError(f"there is no event {number}; `tir events` numbers them")
        chosen = indexes[number - 1]
    else:
        matches = []
        for index in indexes:
            try:
                title = parse_line(lines[index]).title
            except ValueError:
                title = lines[index]
            if wanted.lower() in title.lower():
                matches.append(index)
        if not matches:
            raise LookupError(f"no event has {which!r} in its title")
        if len(matches) > 1:
            raise LookupError(f"{len(matches)} events have {which!r} in their title; remove one by its number")
        chosen = matches[0]
    removed = lines.pop(chosen)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return parse_line(removed)


def add_many(reminders: Sequence[Reminder], path: Path | None = None) -> Path:
    """Appends events to the file, creating it with a short guide."""
    path = path or events_file()
    lines = _lines(path) or HEADER.rstrip("\n").splitlines()
    lines += [reminder.line() for reminder in reminders]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def from_calendar(
    items: Sequence[CalendarEvent], today: datetime.date, existing: Sequence[Reminder] = ()
) -> tuple[list[Reminder], dict[str, int]]:
    """The events of a calendar file as events of tir, and how many were left out and why.

    Yearly events repeat on their Gregorian day; single events from today on are kept, on their
    Jalali day, with their time; events that repeat in other ways cannot be repeated by tir.
    """
    found: list[Reminder] = []
    seen = {reminder.line() for reminder in existing}
    skipped = {"past": 0, "repeating": 0, "known": 0}
    for item in items:
        title = " ".join(item.summary.split()) or "(no title)"
        if item.repeat == "yearly":
            if item.until is not None and item.until < today:
                skipped["past"] += 1
                continue
            reminder = Reminder(title, "yearly", True, item.date.month, item.date.day)
        elif item.repeat:
            skipped["repeating"] += 1
            continue
        elif item.date < today:
            skipped["past"] += 1
            continue
        else:
            year, month, day = jalali.from_gregorian(item.date)
            reminder = Reminder(f"{title} {item.time}" if item.time else title, "once", False, month, day, year)
        if reminder.line() in seen:
            skipped["known"] += 1
            continue
        seen.add(reminder.line())
        found.append(reminder)
    return found, skipped


def upcoming(reminders: Sequence[Reminder], today: datetime.date, days: int) -> list[tuple[datetime.date, Reminder]]:
    """The events from today to ``days`` days later, in order."""
    end = today + datetime.timedelta(days=days)
    found = [(date, reminder) for reminder in reminders for date in reminder.dates(today, end)]
    return sorted(found, key=lambda item: item[0])
