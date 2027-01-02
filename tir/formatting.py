"""Output for scripts and status bars (--json and --format), and reading dates."""

from __future__ import annotations

import datetime
import json
import re
from collections.abc import Sequence
from typing import Any

from . import jalali, prayer, render
from .holidays import Holiday
from .model import (
    GREGORIAN_MONTHS,
    GREGORIAN_MONTHS_FA,
    GREGORIAN_SEASONS,
    HIJRI_MONTHS,
    HIJRI_MONTHS_FA,
    SOLAR_MONTHS,
    SOLAR_MONTHS_FA,
    SOLAR_SEASONS,
    SOLAR_SEASONS_FA,
    WEEKDAYS,
    WEEKDAYS_EN,
    WEEKDAYS_FA,
    Snapshot,
    gregorian_season,
    solar_season,
)

_TO_PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_TO_ASCII_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_DATE_PATTERN = re.compile(r"(\d{3,4})[/.\-](\d{1,2})[/.\-](\d{1,2})")
_RELATIVE_WORDS = {
    "today": 0,
    "emruz": 0,
    "امروز": 0,
    "tomorrow": 1,
    "farda": 1,
    "فردا": 1,
    "yesterday": -1,
    "dirooz": -1,
    "diruz": -1,
    "دیروز": -1,
}

FORMAT_FIELDS = {
    "date": "Jalali date, e.g. 1405/10/10",
    "jy, jm, jd": "Jalali year, month and day (numbers)",
    "jmonth, jmonth_fa": "Jalali month name: Dey, دی",
    "weekday, weekday_en, weekday_fa": "5-Shanbeh, Thursday, پنج‌شنبه",
    "gdate": "Gregorian date, e.g. 2026-12-31",
    "gy, gm, gd, gmonth, gmonth_fa": "Gregorian year, month, day and month name",
    "hdate, hy, hm, hd, hmonth, hmonth_fa": "Hijri date (empty when unknown)",
    "season, season_en, season_fa": "Zemestan, Winter, زمستان",
    "doy, days_in_year, progress": "day of the year, its length and percent",
    "nowruz": "days until Nowruz",
    "time, hour, minute": "the current time",
    "azan, azan_fa, azan_time, azan_in, city": "the next call to prayer in $TIR_CITY: Azan-e Zohr, 11:39, 4h 40m",
}


def persian_digits(text: str) -> str:
    """Writes the digits 0-9 of a text as Persian digits."""
    return text.translate(_TO_PERSIAN_DIGITS)


def parse_date(text: str, today: datetime.date) -> datetime.date:
    """Reads 1405/10/10 (Jalali), 2026-12-31 (Gregorian), today, tomorrow, yesterday or +N.

    Persian and Arabic digits are accepted; years before 1700 are Jalali.
    """
    cleaned = text.strip().lower().translate(_TO_ASCII_DIGITS)
    if cleaned in _RELATIVE_WORDS:
        return today + datetime.timedelta(days=_RELATIVE_WORDS[cleaned])
    if re.fullmatch(r"[+-]\d+", cleaned):
        return today + datetime.timedelta(days=int(cleaned))
    match = _DATE_PATTERN.fullmatch(cleaned)
    if not match:
        raise ValueError(f"{text!r} is not a date; use 1405/10/10, 2026-12-31, today, tomorrow or +N")
    year, month, day = (int(part) for part in match.groups())
    if year < 1700:
        return jalali.to_gregorian(year, month, day)
    return datetime.date(year, month, day)


def date_fields(today: datetime.date, hijri: tuple[int, int, int] | None = None) -> dict[str, Any]:
    """The fields of --format that depend on the day only; ``hijri`` is (year, month, day) when known."""
    solar = jalali.date_info(today)
    day_of_year = jalali.day_of_year(solar.month, solar.day)
    days_in_year = jalali.year_length(solar.year)
    values: dict[str, Any] = {
        "date": f"{solar.year}/{solar.month:02d}/{solar.day:02d}",
        "jy": solar.year,
        "jm": solar.month,
        "jd": solar.day,
        "jmonth": SOLAR_MONTHS[solar.month - 1],
        "jmonth_fa": SOLAR_MONTHS_FA[solar.month - 1],
        "weekday": WEEKDAYS[solar.weekday],
        "weekday_en": WEEKDAYS_EN[solar.weekday],
        "weekday_fa": WEEKDAYS_FA[solar.weekday],
        "gdate": today.isoformat(),
        "gy": today.year,
        "gm": today.month,
        "gd": today.day,
        "gmonth": GREGORIAN_MONTHS[today.month - 1],
        "gmonth_fa": GREGORIAN_MONTHS_FA[today.month - 1],
        "hdate": "",
        "hy": "",
        "hm": "",
        "hd": "",
        "hmonth": "",
        "hmonth_fa": "",
        "season": SOLAR_SEASONS[solar_season(solar.month)],
        "season_en": GREGORIAN_SEASONS[gregorian_season(today.month)],
        "season_fa": SOLAR_SEASONS_FA[solar_season(solar.month)],
        "doy": day_of_year,
        "days_in_year": days_in_year,
        "progress": round(100 * day_of_year / days_in_year),
        "nowruz": (jalali.nowruz(solar.year + 1) - today).days if solar.year < jalali.MAX_YEAR else "",
    }
    if hijri is not None:
        year, month, day = hijri
        values.update(
            {
                "hdate": f"{year}/{month:02d}/{day:02d}",
                "hy": year,
                "hm": month,
                "hd": day,
                "hmonth": HIJRI_MONTHS[month - 1],
                "hmonth_fa": HIJRI_MONTHS_FA[month - 1],
            }
        )
    return values


def fields(
    snapshot: Snapshot,
    now: datetime.datetime,
    city: prayer.City | None = None,
    times: prayer.PrayerTimes | None = None,
) -> dict[str, Any]:
    """The values that --format can use; the next call to prayer is in ``city`` (today's ``times``)."""
    gregorian, hijri = snapshot.gregorian, snapshot.hijri
    today = datetime.date(gregorian.year, gregorian.month, gregorian.day)
    values = date_fields(today, (hijri.year, hijri.month, hijri.day) if hijri is not None else None)
    values.update(
        {
            "time": now.strftime("%H:%M"),
            "hour": now.hour,
            "minute": now.minute,
            "azan": "",
            "azan_fa": "",
            "azan_time": "",
            "azan_in": "",
            "city": "",
        }
    )
    if city is not None:
        key, moment = prayer.next_azan(city, now, times)
        values.update(
            {
                "azan": prayer.label(key),
                "azan_fa": prayer.label(key, persian=True),
                "azan_time": f"{moment:%H:%M}",
                "azan_in": render.duration(moment - now),
                "city": city.name,
            }
        )
    return values


def format_today(
    template: str,
    snapshot: Snapshot,
    now: datetime.datetime,
    persian: bool = False,
    city: prayer.City | None = None,
    times: prayer.PrayerTimes | None = None,
) -> str:
    """Fills a template such as "{weekday_fa} {jd} {jmonth_fa}"; raises ValueError on mistakes."""
    try:
        text = template.format_map(fields(snapshot, now, city, times))
    except KeyError as error:
        raise ValueError(
            "unknown field {{{}}} in the format; the fields are: {}".format(
                error.args[0], ", ".join(name for names in FORMAT_FIELDS for name in names.split(", "))
            )
        ) from error
    except (IndexError, ValueError, TypeError) as error:
        raise ValueError(f"invalid format {template!r} ({error})") from error
    return persian_digits(text) if persian else text


def to_json(
    snapshot: Snapshot,
    now: datetime.datetime,
    next_holiday: Holiday | None = None,
    city: prayer.City | None = None,
    times: prayer.PrayerTimes | None = None,
    reminders: Sequence[tuple[datetime.date, str]] = (),
) -> str:
    """Today's data as JSON; ``reminders`` are your coming events as (day, title) pairs."""
    values = fields(snapshot, now)
    solar, gregorian, hijri = snapshot.solar, snapshot.gregorian, snapshot.hijri
    today = datetime.date(gregorian.year, gregorian.month, gregorian.day)
    cell = next((day for day in snapshot.calendar.days if day.is_today), None)
    events: list[dict[str, Any]] = [
        {"title": event.title, "is_holiday": event.is_holiday}
        for event in snapshot.calendar.events
        if (event.month, event.day) == (solar.month, solar.day)
    ]
    data: dict[str, Any] = {
        "source": snapshot.source,
        "jalali": {
            "date": values["date"],
            "year": solar.year,
            "month": solar.month,
            "day": solar.day,
            "month_name": values["jmonth"],
            "month_name_fa": values["jmonth_fa"],
            "weekday": values["weekday"],
            "weekday_fa": values["weekday_fa"],
            "day_of_year": values["doy"],
            "days_in_year": values["days_in_year"],
            "is_leap_year": jalali.is_leap(solar.year),
            "season": values["season"],
            "season_fa": values["season_fa"],
        },
        "gregorian": {
            "date": today.isoformat(),
            "year": gregorian.year,
            "month": gregorian.month,
            "day": gregorian.day,
            "month_name": values["gmonth"],
            "weekday": values["weekday_en"],
        },
        "hijri": None,
        "is_holiday": bool(cell and cell.is_holiday),
        "is_friday": solar.weekday == 6,
        "events": events,
        "days_to_nowruz": values["nowruz"] if values["nowruz"] != "" else None,
        "next_holiday": None,
        "next_azan": None,
        "reminders": [
            {
                "jalali": "{}/{:02d}/{:02d}".format(*jalali.from_gregorian(date)),
                "gregorian": date.isoformat(),
                "days_left": (date - today).days,
                "title": title,
            }
            for date, title in reminders
        ],
        "quote": {"text": snapshot.quote.text, "author": snapshot.quote.author} if snapshot.quote else None,
        "time": now.isoformat(timespec="seconds"),
    }
    if hijri is not None:
        data["hijri"] = {
            "date": values["hdate"],
            "year": hijri.year,
            "month": hijri.month,
            "day": hijri.day,
            "month_name": values["hmonth"],
            "month_name_fa": values["hmonth_fa"],
        }
    if next_holiday is not None:
        date = next_holiday.date
        data["next_holiday"] = {
            "jalali": f"{next_holiday.year}/{next_holiday.month:02d}/{next_holiday.day:02d}",
            "gregorian": date.isoformat(),
            "days_left": (date - today).days,
            "name": next_holiday.label(),
            "titles": list(next_holiday.titles),
        }
    if city is not None:
        key, moment = prayer.next_azan(city, now, times)
        data["next_azan"] = {
            "name": prayer.label(key),
            "name_fa": prayer.label(key, persian=True),
            "time": moment.isoformat(timespec="minutes"),
            "minutes_left": int((moment - now).total_seconds() // 60),
            "city": city.name,
            "city_fa": city.name_fa,
        }
    return json.dumps(data, ensure_ascii=False, indent=2)
