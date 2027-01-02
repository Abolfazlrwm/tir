"""``tir greet``: a short greeting for the start of a terminal.

``tir setup`` runs it in every new terminal, so it must be quick and must never wait for the
network. This module works out the facts of the day from the offline calendar and what the
cache already has (this year's calendar of time.ir however old it is, and today's official
prayer times of Tehran) and saves them; the next terminals of the day print them through the
quick path (``tir.quick``). When the calendar is missing or a week old, a copy of tir
downloads it in the background for the next terminals.
"""

from __future__ import annotations

import contextlib
import datetime
import os
import re
from collections.abc import Sequence
from typing import Any

from . import astro, cache, config, data, events, formatting, holidays, i18n, jalali, prayer, quick
from .model import (
    GREGORIAN_MONTHS,
    GREGORIAN_MONTHS_FA,
    HIJRI_MONTHS,
    HIJRI_MONTHS_FA,
    SOLAR_MONTHS,
    SOLAR_MONTHS_FA,
    WEEKDAYS,
    WEEKDAYS_EN,
    WEEKDAYS_FA,
    YearCalendar,
    solar_season,
)
from .render import relative_days
from .style import Painter

REFRESH_AFTER_DAYS = 7  # how old the saved calendar of the year may get
TAHVIL_DAYS = 30  # from this many days before Nowruz, count down to the Tahvil
RAMADAN = 9
SEASON_STYLES = ("spring", "summer", "autumn", "winter")
SPECIAL_DAYS = {(9, 30): "Shab-e Yalda"}
SPECIAL_DAYS_FA = {"Shab-e Yalda": "شب یلدا"}
MAX_REMINDERS = 3

Part = list[list[str]]  # [[text, style], ...]


def chaharshanbe_suri(year: int) -> datetime.date:
    """The Tuesday before the last Wednesday of a Jalali year (the evening of Chaharshanbe Suri)."""
    last = jalali.to_gregorian(year, 12, jalali.month_length(year, 12))
    wednesday = last - datetime.timedelta(days=(last.weekday() - 2) % 7)
    return wednesday - datetime.timedelta(days=1)


def special_day(today: datetime.date, persian: bool = False) -> str:
    info = jalali.date_info(today)
    if today == chaharshanbe_suri(info.year):
        return "چهارشنبه\u200cسوری" if persian else "Chaharshanbe Suri"
    name = SPECIAL_DAYS.get((info.month, info.day), "")
    return SPECIAL_DAYS_FA.get(name, name) if persian else name


def hijri_date(year: YearCalendar | None, date: datetime.date) -> tuple[int, int, int] | None:
    """The official Hijri date of a day, from the calendar of time.ir when it has the day."""
    if year is None:
        return None
    solar = jalali.from_gregorian(date)
    return year.hijri_date(solar[1], solar[2]) if solar[0] == year.year else None


def _times(times: prayer.PrayerTimes, persian: bool = False) -> dict[str, list[str]]:
    return {key: [prayer.label(key, persian), times.times[key]] for key in prayer.AZANS}


def clean_title(title: str) -> str:
    """A title of time.ir without the years in brackets, e.g. "[1365 خورشیدی]"."""
    return re.sub(r"\s*\[[^\]]*\]", "", title).strip()


def holiday_label(holiday: holidays.Holiday, persian: bool = False) -> str:
    """The name of a holiday: in English, or its Persian titles of time.ir with Persian digits."""
    if not persian:
        return holiday.label()
    titles = [clean_title(title) for title in holiday.titles]
    return i18n.digits(" / ".join(title for title in titles if title))


def facts(
    now: datetime.datetime,
    city: prayer.City,
    year: YearCalendar | None,
    times: prayer.PrayerTimes,
    reminders: Sequence[tuple[datetime.date, events.Reminder]],
    newer: str = "",
    language: str = "en",
    poem: Sequence[str] | None = None,
) -> dict[str, Any]:
    """What the greeting of the day says; ``year`` is this year's calendar of time.ir, when saved.

    ``newer`` is a new version of tir that is out, to tell about; ``language`` is "en" or "fa"
    (Persian); ``poem`` is a couplet for a line of its own.

    The parts of a line are lists of [text, style]; "azan" and "tahvil" are counted down when
    the greeting is printed (see ``tir.quick``).
    """
    persian = language == "fa"
    number = i18n.digits if persian else str
    today = now.date()
    solar = jalali.date_info(today)

    holiday_today = ""
    next_holiday: holidays.Holiday | None = None
    if year is not None and year.year == solar.year:
        calendar = year.month(solar.month)
        day = calendar.day(solar.day)
        if day is not None and day.is_holiday:
            titles = [event.title for event in calendar.events_on(solar.day) if event.is_holiday]
            holiday = holidays.Holiday(solar.year, solar.month, solar.day, titles)
            holiday_today = holiday_label(holiday, persian) or ("تعطیل" if persian else "holiday")
        next_holiday = holidays.next_holiday(year, today)

    if persian:
        month_name, weekday = SOLAR_MONTHS_FA[solar.month - 1], WEEKDAYS_FA[solar.weekday]
    else:
        month_name, weekday = SOLAR_MONTHS[solar.month - 1], WEEKDAYS[solar.weekday]
    jalali_date: Part = [[weekday, "weekday"], [" ", ""], [number(f"{solar.day} {month_name} {solar.year}"), "title"]]
    dates: list[Part] = [jalali_date]
    if holiday_today:
        dates.append([[holiday_today, "holiday"]])
    special = special_day(today, persian)
    if special:
        dates.append([[special, "accent"]])
    if persian:
        gregorian = i18n.digits(f"{today.day} {GREGORIAN_MONTHS_FA[today.month - 1]} {today.year}")
    else:
        gregorian = f"{WEEKDAYS_EN[solar.weekday]} {today.day} {GREGORIAN_MONTHS[today.month - 1]} {today.year}"
    dates.append([[gregorian, "note"]])
    hijri = hijri_date(year, today)
    if hijri is not None:
        hijri_months = HIJRI_MONTHS_FA if persian else HIJRI_MONTHS
        dates.append([[number(f"{hijri[2]} {hijri_months[hijri[1] - 1]} {hijri[0]}"), "note"]])

    def soon(days: int) -> str:
        return "، " + i18n.relative_days(days) if persian else " " + relative_days(days)

    coming: list[Part | str] = ["azan"]
    if next_holiday is not None:
        days = (next_holiday.date - today).days
        coming.append([[holiday_label(next_holiday, persian), "holiday"], [soon(days), "note"]])
    tahvil = ""
    found = astro.coming_nowruz(today)
    if found is not None:
        new_year, days = found
        if days <= TAHVIL_DAYS:
            tahvil = astro.to_minute(astro.tahvil(new_year)).isoformat()
            coming.append("tahvil")
        elif persian:
            coming.append([[i18n.digits(f"{days} روز تا "), "note"], [i18n.digits(f"نوروز {new_year}"), "good"]])
        else:
            coming.append([[f"Nowruz {new_year}", "good"], [f" in {days} days", "note"]])

    notes: list[Part] = []
    for date, reminder in reminders:
        days = (date - today).days
        label = number(reminder.label(date))
        if days == 0:
            notes.append([["امروز: " if persian else "Today: ", "accent"], [label, "title"]])
        else:
            notes.append([[label, "title"], [soon(days), "note"]])
    if len(notes) > MAX_REMINDERS:
        more = len(notes) - MAX_REMINDERS
        notes = [*notes[:MAX_REMINDERS], [[i18n.digits(f"و {more} مورد دیگر") if persian else f"+{more} more", "note"]]]
    if newer:
        notes.append(
            [[f"tir {newer} آمده است: " if persian else f"tir {newer} is out: ", "note"], ["tir update", "accent"]]
        )

    short: list[Part | str] = [jalali_date, "azan"]
    if holiday_today:
        short.append([[holiday_today, "holiday"]])
    if reminders and reminders[0][0] == today:
        short.append(notes[0])

    hijri_tomorrow = hijri_date(year, today + datetime.timedelta(days=1))
    tomorrow = prayer.compute(city, today + datetime.timedelta(days=1))
    lines: list[list[Part | str]] = [list(dates), coming]
    if notes:
        lines.append(list(notes))
    return {
        "bar": "holiday" if holiday_today else SEASON_STYLES[solar_season(solar.month)],
        "lines": lines,
        "short_line": short,
        "times": {"today": _times(times, persian), "tomorrow": _times(tomorrow, persian)},
        "azan_names": {key: [prayer.label(key), prayer.label(key, persian=True)] for key in prayer.AZANS},
        "ramadan": [
            hijri is not None and hijri[1] == RAMADAN,
            hijri_tomorrow is not None and hijri_tomorrow[1] == RAMADAN,
        ],
        "tahvil": tahvil,
        "city": city.key,
        "city_name": city.name_fa if persian else city.name,
        "language": language,
        "fields": formatting.date_fields(today, hijri),
        "poem": [str(part) for part in poem] if poem else [],
    }


def refresh_in_background(today: datetime.date) -> bool:
    """Starts a copy of tir that downloads the data of time.ir, at most once a day."""
    stamp = "refresh.stamp"
    if quick.read_stamp(stamp) == today.isoformat() or not quick.write_stamp(stamp, today.isoformat()):
        return False
    import subprocess

    from .shells import this_program

    options: dict[str, Any] = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if os.name == "nt":  # no window, and out of reach of the Ctrl+C of the terminal
        options["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0
        )
    else:
        options["start_new_session"] = True
    try:
        subprocess.Popen([*this_program(), "greet", "--refresh"], **options)
    except OSError:
        return False
    return True


def refresh(today: datetime.date) -> None:
    """Downloads today's data, this year's calendar and Tehran's prayer times into the cache; looks
    for a new version of tir once a week (tir config update_check) and downloads the couplet of the
    day (tir config greeting_poem)."""
    data.Data(today, refresh=True).prefetch(snapshot=True, year=True, prayer_times=True)
    if config.is_on("update_check"):
        from . import update

        if update.check_due(today):
            with contextlib.suppress(update.UpdateError):
                update.remember(update.latest(), today)
    if config.is_on("greeting_poem"):
        with contextlib.suppress(Exception):  # no couplet today: the greeting goes on without it
            save_poem(today)


def save_poem(today: datetime.date) -> list[str]:
    """Downloads a ghazal of Hafez from ganjoor.net and keeps one of its couplets for the day."""
    import random

    from . import fal

    ghazal = fal.fetch()
    couplet = random.Random(today.toordinal()).choice(ghazal.couplets)
    cache.save("poem", {"couplet": list(couplet), "title": ghazal.title, "url": ghazal.url}, today)
    return list(couplet)


def saved_poem() -> tuple[datetime.date, list[str]] | None:
    """The last couplet downloaded for the greeting, and its day."""
    found = cache.load_saved("poem")
    if found is None:
        return None
    couplet = found[1].get("couplet")
    if not (isinstance(couplet, list) and len(couplet) == 2 and all(isinstance(part, str) for part in couplet)):
        return None
    return found[0], couplet


def _newer() -> str:
    """A new version of tir found by the last check, or ""."""
    if not config.is_on("update_check"):
        return ""
    from . import update

    found = update.remembered()
    return found if update.is_newer(found) else ""


def build(now: datetime.datetime, city: prayer.City, background: bool = True, save: bool = True) -> dict[str, Any]:
    """Works out the facts of the day (and saves them for the quick path, with ``save``).

    With ``background``, the data of time.ir and the couplet of the day are downloaded in the
    background when they are old or missing.
    """
    today = now.date()
    saved = data.saved_year(jalali.from_gregorian(today)[0], today)
    poem_on = config.is_on("greeting_poem")
    poem = saved_poem() if poem_on else None
    stale = saved is None or (today - saved[0]).days >= REFRESH_AFTER_DAYS
    if background and (stale or (poem_on and (poem is None or poem[0] != today))):
        refresh_in_background(today)
    times: prayer.PrayerTimes | None = None
    if city.key == prayer.DEFAULT_CITY:
        times = data.official_times(cache.load("prayer-tehran", today), today)
    times = times or prayer.compute(city, today)
    reminders: list[tuple[datetime.date, events.Reminder]] = []
    if events.events_file().exists():
        reminders = events.upcoming(events.load()[0], today, int(config.get("reminders")))
    day = facts(
        now,
        city,
        saved[1] if saved else None,
        times,
        reminders,
        _newer(),
        language=config.get("language"),
        poem=poem[1] if poem else None,
    )
    day.update(
        short=config.get("greeting") == "short",
        once=config.is_on("greeting_once"),
        theme=config.get("theme"),
        persian=config.get("persian"),
    )
    if save:
        quick.save({**day, "signature": quick.signature(today)})
    return day


def run(
    now: datetime.datetime,
    city: prayer.City,
    paint: Painter,
    short: bool | None = None,
    once: bool | None = None,
    width: int | None = None,
    background: bool = True,
    save: bool = True,
) -> str:
    """The greeting of ``now``; empty when it was already shown today and ``once`` is on.

    ``save`` keeps the facts of the day for the quick path (only for the city of the settings).
    """
    today = now.date()
    once = config.is_on("greeting_once") if once is None else once
    if once and quick.read_stamp(quick.GREETED_FILE) == today.isoformat():
        return ""
    day = build(now, city, background, save)
    lines = quick.render(
        day, now, paint, bool(day["short"]) if short is None else short, width or quick.terminal_width()
    )
    if once:
        quick.write_stamp(quick.GREETED_FILE, today.isoformat())
    return "\n".join(lines)
