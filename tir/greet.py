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
from collections.abc import Sequence
from typing import Any

from . import astro, cache, config, data, events, holidays, jalali, prayer, quick
from .model import GREGORIAN_MONTHS, HIJRI_MONTHS, SOLAR_MONTHS, WEEKDAYS, WEEKDAYS_EN, YearCalendar, solar_season
from .render import relative_days
from .style import Painter

REFRESH_AFTER_DAYS = 7  # how old the saved calendar of the year may get
TAHVIL_DAYS = 30  # from this many days before Nowruz, count down to the Tahvil
RAMADAN = 9
SEASON_STYLES = ("spring", "summer", "autumn", "winter")
SPECIAL_DAYS = {(9, 30): "Shab-e Yalda"}
MAX_REMINDERS = 3

Part = list[list[str]]  # [[text, style], ...]


def chaharshanbe_suri(year: int) -> datetime.date:
    """The Tuesday before the last Wednesday of a Jalali year (the evening of Chaharshanbe Suri)."""
    last = jalali.to_gregorian(year, 12, jalali.month_length(year, 12))
    wednesday = last - datetime.timedelta(days=(last.weekday() - 2) % 7)
    return wednesday - datetime.timedelta(days=1)


def special_day(today: datetime.date) -> str:
    info = jalali.date_info(today)
    if today == chaharshanbe_suri(info.year):
        return "Chaharshanbe Suri"
    return SPECIAL_DAYS.get((info.month, info.day), "")


def _hijri(year: YearCalendar | None, date: datetime.date) -> tuple[int, int, int] | None:
    if year is None:
        return None
    solar = jalali.from_gregorian(date)
    return year.hijri_date(solar[1], solar[2]) if solar[0] == year.year else None


def _times(times: prayer.PrayerTimes) -> dict[str, list[str]]:
    return {key: [prayer.label(key), times.times[key]] for key in prayer.AZANS}


def facts(
    now: datetime.datetime,
    city: prayer.City,
    year: YearCalendar | None,
    times: prayer.PrayerTimes,
    reminders: Sequence[tuple[datetime.date, events.Reminder]],
    newer: str = "",
) -> dict[str, Any]:
    """What the greeting of the day says; ``year`` is this year's calendar of time.ir, when saved.

    ``newer`` is a new version of tir that is out, to tell about.

    The parts of a line are lists of [text, style]; "azan" and "tahvil" are counted down when
    the greeting is printed (see ``tir.quick``).
    """
    today = now.date()
    solar = jalali.date_info(today)

    holiday_today = ""
    next_holiday: holidays.Holiday | None = None
    if year is not None and year.year == solar.year:
        calendar = year.month(solar.month)
        day = calendar.day(solar.day)
        if day is not None and day.is_holiday:
            titles = [event.title for event in calendar.events_on(solar.day) if event.is_holiday]
            holiday_today = holidays.Holiday(solar.year, solar.month, solar.day, titles).label() or "holiday"
        next_holiday = holidays.next_holiday(year, today)

    jalali_date: Part = [
        [WEEKDAYS[solar.weekday], "weekday"],
        [" ", ""],
        [f"{solar.day} {SOLAR_MONTHS[solar.month - 1]} {solar.year}", "title"],
    ]
    dates: list[Part] = [jalali_date]
    if holiday_today:
        dates.append([[holiday_today, "holiday"]])
    special = special_day(today)
    if special:
        dates.append([[special, "accent"]])
    gregorian = f"{WEEKDAYS_EN[solar.weekday]} {today.day} {GREGORIAN_MONTHS[today.month - 1]} {today.year}"
    dates.append([[gregorian, "note"]])
    hijri = _hijri(year, today)
    if hijri is not None:
        dates.append([[f"{hijri[2]} {HIJRI_MONTHS[hijri[1] - 1]} {hijri[0]}", "note"]])

    coming: list[Part | str] = ["azan"]
    if next_holiday is not None:
        days = (next_holiday.date - today).days
        coming.append([[next_holiday.label(), "holiday"], [" " + relative_days(days), "note"]])
    tahvil = ""
    found = astro.coming_nowruz(today)
    if found is not None:
        new_year, days = found
        if days <= TAHVIL_DAYS:
            tahvil = astro.to_minute(astro.tahvil(new_year)).isoformat()
            coming.append("tahvil")
        else:
            coming.append([[f"Nowruz {new_year}", "good"], [f" in {days} days", "note"]])

    notes: list[Part] = []
    for date, reminder in reminders:
        days = (date - today).days
        if days == 0:
            notes.append([["Today: ", "accent"], [reminder.label(date), "title"]])
        else:
            notes.append([[reminder.label(date), "title"], [" " + relative_days(days), "note"]])
    if len(notes) > MAX_REMINDERS:
        notes = [*notes[:MAX_REMINDERS], [[f"+{len(notes) - MAX_REMINDERS} more", "note"]]]
    if newer:
        notes.append([[f"tir {newer} is out: ", "note"], ["tir update", "accent"]])

    short: list[Part | str] = [jalali_date, "azan"]
    if holiday_today:
        short.append([[holiday_today, "holiday"]])
    if reminders and reminders[0][0] == today:
        short.append(notes[0])

    hijri_tomorrow = _hijri(year, today + datetime.timedelta(days=1))
    tomorrow = prayer.compute(city, today + datetime.timedelta(days=1))
    lines: list[list[Part | str]] = [list(dates), coming]
    if notes:
        lines.append(list(notes))
    return {
        "bar": "holiday" if holiday_today else SEASON_STYLES[solar_season(solar.month)],
        "lines": lines,
        "short_line": short,
        "times": {"today": _times(times), "tomorrow": _times(tomorrow)},
        "ramadan": [
            hijri is not None and hijri[1] == RAMADAN,
            hijri_tomorrow is not None and hijri_tomorrow[1] == RAMADAN,
        ],
        "tahvil": tahvil,
        "city": city.key,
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
    """Downloads today's data, this year's calendar and Tehran's prayer times into the cache,
    and looks for a new version of tir (tir config update_check)."""
    data.Data(today, refresh=True).prefetch(snapshot=True, year=True, prayer_times=True)
    if config.is_on("update_check"):
        from . import update

        with contextlib.suppress(update.UpdateError):
            update.remember(update.latest(), today)


def _newer() -> str:
    """A new version of tir found by the last check, or ""."""
    if not config.is_on("update_check"):
        return ""
    from . import update

    found = update.remembered()
    return found if update.is_newer(found) else ""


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
    once_setting = config.is_on("greeting_once")
    once = once_setting if once is None else once
    if once and quick.read_stamp(quick.GREETED_FILE) == today.isoformat():
        return ""
    saved = data.saved_year(jalali.from_gregorian(today)[0], today)
    if background and (saved is None or (today - saved[0]).days >= REFRESH_AFTER_DAYS):
        refresh_in_background(today)
    times: prayer.PrayerTimes | None = None
    if city.key == prayer.DEFAULT_CITY:
        times = data.official_times(cache.load("prayer-tehran", today), today)
    times = times or prayer.compute(city, today)
    reminders: list[tuple[datetime.date, events.Reminder]] = []
    if events.events_file().exists():
        reminders = events.upcoming(events.load()[0], today, int(config.get("reminders")))
    short_setting = config.get("greeting") == "short"
    day = facts(now, city, saved[1] if saved else None, times, reminders, _newer())
    day.update(short=short_setting, once=once_setting, theme=config.get("theme"), persian=config.get("persian"))
    if save:
        quick.save({**day, "signature": quick.signature(today)})
    lines = quick.render(day, now, paint, short_setting if short is None else short, width or quick.terminal_width())
    if once:
        quick.write_stamp(quick.GREETED_FILE, today.isoformat())
    return "\n".join(lines)
