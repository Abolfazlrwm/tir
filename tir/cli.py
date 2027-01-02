"""The ``tir`` command."""

from __future__ import annotations

import argparse
import datetime
import os
import re
import sys
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from . import (
    __issues_url__,
    __original_url__,
    __url__,
    __version__,
    config,
    holidays,
    jalali,
    prayer,
    prompts,
    render,
)
from .data import Data
from .model import SOLAR_MONTHS, SOLAR_MONTHS_FA, Snapshot
from .style import Painter, painter, prepare_output

if TYPE_CHECKING:
    from .events import Reminder

# Modules that take a while to load (the network, desktop notifications, subprocesses) are
# imported by the commands that use them, so that "tir greet" starts quickly.

ABOUT = f"""\
tir {__version__}: Iran's calendar in your terminal, powered by https://www.time.ir

Today's Jalali, Gregorian and Hijri dates, the calendar of any month with its official
holidays, the whole year, prayer times, a live dashboard, a greeting for every new terminal,
your own events, countdowns and the moment of Nowruz. Works on Linux, macOS and Windows,
with no dependencies.

Project page:  {__url__}
Based on the original tir by Pouriya Jahanbakhsh: {__original_url__}
"""

DESCRIPTION = """\
Iran's calendar in your terminal: today's Jalali, Gregorian and Hijri dates, this month's
calendar with its official holidays, and more. Powered by https://www.time.ir.
"""

EPILOG = """\
commands:
  tir                       today: dates, calendar, year progress, next holiday and azan
  tir cal [MONTH] [YEAR]    a month: tir cal, tir cal 11, tir cal bahman 1406
  tir year [YEAR]           the twelve months of a year
  tir holidays [YEAR]       the official holidays of a year, with a countdown
  tir convert DATE          1405/10/10 <-> 2026-12-31; also today, tomorrow, +10
  tir azan [CITY]           prayer times (Oghat-e Shar'i) of Iranian cities
  tir live [CITY]           a live dashboard with a big clock and countdowns
  tir greet                 two short lines for a new terminal
  tir setup                 greet in every new terminal: PowerShell, bash, zsh, fish
  tir events                your birthdays, anniversaries and appointments
  tir until TARGET          a countdown: tir until nowruz, tir until 1406/01/01
  tir age BIRTHDAY          an age in the Jalali calendar and the next birthday
  tir nowruz [YEAR]         the moment of Tahvil-e Sal and the countdown to it
  tir agenda [DAYS]         the coming holidays, special days and your events in one list
  tir browse [DATE]         a calendar to walk through with the arrow keys
  tir fal                   a fal of Hafez from ganjoor.net
  tir notify install        notifications at each azan, for your events and holidays
  tir prompt                today's date for the prompt of a shell (--print starship)
  tir config [KEY] [VALUE]  settings: city, language, theme, greeting and more
  tir doctor                what tir sees on this computer

examples:
  tir setup                 the greeting in every new terminal (undo: tir setup --remove)
  tir events add 1370/05/12 "Sara's birthday" --yearly
  tir config city shiraz    prayer times of Shiraz everywhere
  tir config language fa    the greeting, the notifications and tir agenda in Persian
  tir events import calendar.ics
                            your events from Google Calendar, Outlook or a phone
  tir -f "{weekday_fa} {jd} {jmonth_fa}" -p
                            one line for a status bar: پنج‌شنبه ۱۰ دی
  tir --json                today's data for scripts
  tir holidays --ics holidays.ics
                            the holidays for Google Calendar, Outlook or a phone

Run "tir COMMAND -h" for the options of a command.
"""

OCCASIONS = {
    "nowruz": ("nowruz", "norooz", "nowrooz", "noruz", "eid", "نوروز", "عید"),
    "yalda": ("yalda", "shab-e yalda", "shabe yalda", "یلدا", "شب یلدا"),
    "suri": ("chaharshanbe suri", "chaharshanbesuri", "suri", "چهارشنبه سوری"),
}


class UsageError(Exception):
    """A mistake in the command line."""


def _add_common_options(parser: argparse.ArgumentParser, main: bool) -> None:
    # Sub-commands do not set these options unless they are given, so that
    # "tir -C cal" and "tir cal -C" both work.
    def default(value: object) -> object:
        return value if main else argparse.SUPPRESS

    group = parser.add_argument_group("output and data")
    group.add_argument("-C", "--color", action="store_false", default=default(True), help="do not use colors")
    group.add_argument("--ascii", action="store_true", default=default(False), help="draw with ASCII characters only")
    group.add_argument(
        "-o",
        "--offline",
        action="store_true",
        default=default(False),
        help="do not connect to time.ir; compute the calendar locally",
    )
    group.add_argument(
        "-u",
        "--update-cache",
        action="store_true",
        default=default(False),
        help="download the data of time.ir again even if it is cached",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tir",
        description=DESCRIPTION,
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    today = parser.add_argument_group("today (tir without a command)")
    add = today.add_argument
    add("-s", "--solar", action="store_false", help="do not show the solar (Jalali) date")
    add("-g", "--gregorian", action="store_false", help="do not show the Gregorian date")
    add("-l", "--lunar", action="store_false", help="do not show the lunar Hijri (Qamari) date")
    add("-t", "--time", action="store_false", help="do not show the time")
    add("-c", "--calendar", action="store_false", help="do not show the calendar")
    add("-i", "--info", action="store_false", help="do not show the year progress, the next holiday and azan")
    add("-e", "--events", action="store_true", help="show today's events and occasions")
    add("-q", "--quote", action="store_false", help="do not show the quote of the day as a notification")
    add("-H", "--holidays", action="store_false", help="do not notify when tomorrow or the day after is a holiday")
    add("--style", choices=render.STYLES, help="the look of the calendar (default: tir config style, modern)")
    add("-j", "--json", action="store_true", help="print today's data as JSON")
    add("-f", "--format", metavar="FORMAT", help='print one line, e.g. "{date}" or "{weekday_fa} {jd} {jmonth_fa}"')
    add("-p", "--persian-digits", action="store_true", help="write the digits of --format in Persian")
    add("-a", "--about", action="store_true", help="show the program's description and exit")
    add("-V", "--version", action="version", version="tir " + __version__)
    _add_common_options(parser, main=True)
    parser.set_defaults(command=None, persian=False)

    commands = parser.add_subparsers(dest="command", title="commands", metavar="COMMAND")

    cal = commands.add_parser(
        "cal",
        aliases=["month"],
        help="show a month",
        description="Show the calendar of a month (this month by default).",
    )
    cal.add_argument("month", nargs="?", help="month: 1-12 or a name such as bahman; or a year such as 1406")
    cal.add_argument("year", nargs="?", help="Jalali year (default: this year)")
    cal.add_argument(
        "-e", "--events", action="store_true", default=argparse.SUPPRESS, help="list the events of the month"
    )
    cal.add_argument(
        "--style", choices=render.STYLES, default=argparse.SUPPRESS, help="the look of the calendar (default: modern)"
    )
    cal.add_argument(
        "-i",
        "--interactive",
        action="store_true",
        default=argparse.SUPPRESS,
        help="walk through the months with the arrow keys (tir browse)",
    )
    _add_common_options(cal, main=False)

    year = commands.add_parser(
        "year", help="show the twelve months of a year", description="Show the twelve months of a Jalali year."
    )
    year.add_argument("year", nargs="?", help="Jalali year (default: this year)")
    _add_common_options(year, main=False)

    holiday = commands.add_parser(
        "holidays",
        aliases=["holiday"],
        help="list the official holidays of a year",
        description="List the official holidays of a Jalali year, with a countdown.",
    )
    holiday.add_argument("year", nargs="?", help="Jalali year (default: this year)")
    holiday.add_argument(
        "--fa",
        dest="persian",
        action="store_true",
        default=argparse.SUPPRESS,
        help="show the Persian titles of time.ir",
    )
    holiday.add_argument(
        "--ics",
        nargs="?",
        const="-",
        metavar="FILE",
        help="write the holidays as an iCalendar file for Google Calendar, Outlook or a phone (without FILE: print it)",
    )
    _add_common_options(holiday, main=False)

    convert = commands.add_parser(
        "convert",
        aliases=["conv"],
        help="convert a date",
        description="Convert a date between the Jalali and Gregorian calendars.",
    )
    convert.add_argument("date", help="1405/10/10, 2026-12-31, today, tomorrow, yesterday or +N")
    convert.add_argument(
        "-e", "--events", action="store_true", default=argparse.SUPPRESS, help="list the events of the day"
    )
    _add_common_options(convert, main=False)

    azan = commands.add_parser(
        "azan",
        aliases=["prayer", "oghat"],
        help="show prayer times",
        description="Show the prayer times (Oghat-e Shar'i) of a city.",
    )
    azan.add_argument("city", nargs="?", help="city in English or Persian (default: tir config city, Tehran)")
    azan.add_argument("-d", "--date", help="another day: 1405/10/20, 2027-01-10, tomorrow or +N")
    azan.add_argument("--list", action="store_true", help="list the cities and exit")
    azan.add_argument(
        "--fa", dest="persian", action="store_true", default=argparse.SUPPRESS, help="Persian names of the prayer times"
    )
    _add_common_options(azan, main=False)

    dashboard = commands.add_parser(
        "live",
        aliases=["watch"],
        help="a live dashboard with a big clock",
        description="A dashboard that updates every second: a big clock, today's dates, the month, and "
        "countdowns to the next azan, the next holiday and Nowruz. Ctrl+C quits.",
    )
    dashboard.add_argument("city", nargs="?", help="city of the prayer times (default: tir config city, Tehran)")
    dashboard.add_argument("--once", action="store_true", help="show the dashboard once and exit")
    _add_common_options(dashboard, main=False)

    greet = commands.add_parser(
        "greet",
        aliases=["hello"],
        help="two short lines for a new terminal",
        description="Two short lines for the start of a terminal: today's dates, the next azan, the next "
        "holiday, Nowruz and your coming events. Quick and offline: it never waits for the network. "
        '"tir setup" shows it in every new terminal.',
    )
    greet.add_argument("city", nargs="?", help="city of the next azan (default: tir config city, Tehran)")
    greet.add_argument(
        "-1", "--short", action="store_const", const=True, default=None, help="one line (tir config greeting short)"
    )
    greet.add_argument(
        "--once",
        action="store_const",
        const=True,
        default=None,
        help="greet in the first terminal of the day only (tir config greeting_once on)",
    )
    greet.add_argument("--refresh", action="store_true", help=argparse.SUPPRESS)
    _add_common_options(greet, main=False)

    setup = commands.add_parser(
        "setup",
        help="greet in every new terminal",
        description="Show the greeting of tir (tir greet) in every new terminal. tir adds a few marked lines "
        "to the startup files of PowerShell, bash, zsh and fish, and removes them with --remove.",
    )
    setup.add_argument(
        "shells",
        nargs="*",
        metavar="SHELL",
        help="powershell, pwsh, bash, zsh or fish (default: the shells used on this computer)",
    )
    setup.add_argument("--remove", action="store_true", help="remove the greeting from the startup files")
    setup.add_argument("--status", action="store_true", help="show which shells greet")
    setup.add_argument(
        "--print", dest="show", action="store_true", help="print the lines for the startup files instead of adding them"
    )
    _add_common_options(setup, main=False)

    events = commands.add_parser(
        "events",
        aliases=["event", "reminders"],
        help="your birthdays, anniversaries and appointments",
        description="Your own events. The greeting and tir remind you of them; they are kept in a text file "
        "that you can edit (tir events --path).",
    )
    actions = events.add_subparsers(dest="action", title="actions", metavar="ACTION")
    event_add = actions.add_parser(
        "add",
        help="add an event",
        description='Add an event, e.g. tir events add 1405/11/03 "Dentist at 16:30".',
    )
    event_add.add_argument(
        "date", help="1405/11/03, 2027-02-14, 05/12 (every year), a day number with --monthly, today, tomorrow, +10"
    )
    event_add.add_argument("title", nargs="+", help="what the event is")
    repeat = event_add.add_mutually_exclusive_group()
    repeat.add_argument(
        "-y", "--yearly", action="store_true", help="every year on this day; with a full date, its years are counted"
    )
    repeat.add_argument("-m", "--monthly", action="store_true", help="every month on this day")
    event_add.add_argument("-g", "--gregorian", action="store_true", help="a day of the Gregorian calendar")
    event_remove = actions.add_parser(
        "remove", aliases=["rm", "delete"], help="remove an event", description="Remove an event."
    )
    event_remove.add_argument("event", help="its number, as tir events shows it, or a word of its title")
    event_import = actions.add_parser(
        "import",
        help="add the events of a calendar file (.ics)",
        description="Add the events of an iCalendar file, e.g. one exported from Google Calendar, Outlook or "
        "a phone. Yearly events repeat every year on their Gregorian day, and single events from today on are "
        "added with their time; events that repeat in other ways, past events and those already there are "
        "left out.",
    )
    event_import.add_argument("source", help="a .ics file, an https:// or webcal:// address, or - for the input")
    event_import.add_argument(
        "-n", "--dry-run", action="store_true", help="show what would be added, without adding it"
    )
    events.add_argument("--path", action="store_true", help="print the path of the events file")
    events.add_argument(
        "--ics",
        nargs="?",
        const="-",
        metavar="FILE",
        help="write the events of the next two years as an iCalendar file (without FILE: print it)",
    )
    _add_common_options(events, main=False)

    until = commands.add_parser(
        "until",
        aliases=["countdown"],
        help="how long until a day",
        description="How long until a day: the days, the weeks and the working days.",
    )
    until.add_argument(
        "target",
        nargs="+",
        help="a date (1406/01/01, 2027-06-01, +100), nowruz, yalda, chaharshanbe suri, or a word of one of your events",
    )
    _add_common_options(until, main=False)

    age = commands.add_parser(
        "age", help="an age in the Jalali calendar", description="An age in the Jalali calendar and the next birthday."
    )
    age.add_argument("birthday", help="1370/05/12 or 1991-08-03")
    _add_common_options(age, main=False)

    nowruz = commands.add_parser(
        "nowruz",
        aliases=["tahvil"],
        help="the moment of Tahvil-e Sal",
        description="The moment of the March equinox that begins a Jalali year (Tahvil-e Sal), and the "
        "countdown to it. Computed locally, to the minute.",
    )
    nowruz.add_argument("year", nargs="?", help="Jalali year (default: the coming Nowruz)")
    _add_common_options(nowruz, main=False)

    settings = commands.add_parser(
        "config",
        aliases=["settings"],
        help="show or change the settings",
        description="Show or change the settings of tir: "
        + ", ".join(f"{item.key} ({item.help})" for item in config.SETTINGS)
        + ".",
    )
    settings.add_argument("key", nargs="?", help=", ".join(item.key for item in config.SETTINGS))
    settings.add_argument("value", nargs="?", help="its new value")
    settings.add_argument("--unset", action="store_true", help="go back to the default value")
    settings.add_argument("--path", action="store_true", help="print the path of the settings file")
    _add_common_options(settings, main=False)

    doctor = commands.add_parser(
        "doctor",
        help="what tir sees on this computer",
        description="What tir sees on this computer: its version, files, settings, shells and whether "
        "time.ir can be reached (-o skips that).",
    )
    _add_common_options(doctor, main=False)

    fal = commands.add_parser(
        "fal",
        aliases=["hafez"],
        help="a fal of Hafez",
        description="A fal of Hafez: one of his ghazals, chosen at random by ganjoor.net (needs the internet).",
    )
    _add_common_options(fal, main=False)

    browse = commands.add_parser(
        "browse",
        help="walk through the calendar with the arrow keys",
        description="A calendar to walk through with the arrow keys; each day shows its dates, holidays, "
        "events, your events, the prayer times and the moon. Q quits.",
    )
    browse.add_argument("date", nargs="?", help="the day to start from: 1405/11/22, 2027-02-10, +30 (default: today)")
    _add_common_options(browse, main=False)

    themes = commands.add_parser(
        "themes", help="show the color themes", description="Show the color themes; choose one with tir config theme."
    )
    _add_common_options(themes, main=False)

    completion = commands.add_parser(
        "completion",
        help="the Tab completion of a shell",
        description="Print the script that completes the commands of tir with the Tab key (tir setup installs it).",
    )
    completion.add_argument("shell", choices=("powershell", "pwsh", "bash", "zsh", "fish"), help="the shell")

    agenda = commands.add_parser(
        "agenda",
        aliases=["upcoming"],
        help="the coming days in one list",
        description="The coming days in one list: the official holidays, Shab-e Yalda, Chaharshanbe Suri, the "
        "Tahvil, the start of Ramadan and your events (in Persian with tir config language fa).",
    )
    agenda.add_argument("days", nargs="?", default="30", help="how many days (default: 30)")
    agenda.add_argument(
        "-a", "--all", dest="occasions", action="store_true", help="also the other occasions of time.ir"
    )
    agenda.add_argument("--fa", dest="persian", action="store_true", default=argparse.SUPPRESS, help="in Persian")
    _add_common_options(agenda, main=False)

    prompt = commands.add_parser(
        "prompt",
        help="today's date for the prompt of a shell",
        description="Today's date for the prompt of a shell, quickly and offline: 12 Dey (or ۱۲ دی with tir "
        "config language fa). --print shows the lines for Starship, Oh My Posh, PowerShell, bash, zsh or fish.",
    )
    prompt.add_argument(
        "format", nargs="?", help='fields of tir -f, e.g. "{weekday_fa} {jd} {jmonth_fa}"; also {time} and {azan_in}'
    )
    prompt.add_argument(
        "-p", "--persian-digits", action="store_true", default=argparse.SUPPRESS, help="write the digits in Persian"
    )
    prompt.add_argument("--print", dest="snippet", metavar="TOOL", choices=prompts.TOOLS, help=", ".join(prompts.TOOLS))
    _add_common_options(prompt, main=False)

    notify_command = commands.add_parser(
        "notify",
        help="notifications at each azan, for your events and holidays",
        description="Notifications at their time, even when no terminal is open: at each azan of your city "
        "(tir config notify_before: minutes before it), your events of the day in the morning and tomorrow's "
        "holiday in the evening. install starts them at every login, remove stops them; test shows one now.",
    )
    notify_command.add_argument(
        "action",
        nargs="?",
        default="status",
        choices=("status", "install", "remove", "test", "watch"),
        help="status (default), install, remove, test, or watch (what runs in the background)",
    )
    notify_command.add_argument("--json", action="store_true", help="the status as JSON")
    _add_common_options(notify_command, main=False)

    update = commands.add_parser(
        "update",
        aliases=["upgrade"],
        help="install the latest version",
        description="Install the latest version of tir, the way tir was installed.",
    )
    update.add_argument("--check", action="store_true", help="only tell whether a new version is out")
    return parser


@dataclass
class Context:
    options: argparse.Namespace
    data: Data
    paint: Painter
    now: datetime.datetime

    @property
    def today(self) -> datetime.date:
        return self.data.today


def _number(text: str) -> int:
    return int(text.strip().translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")))


def _year(text: str | None, default: int) -> int:
    if text is None:
        return default
    try:
        year = _number(text)
    except ValueError:
        raise UsageError(f"{text!r} is not a year") from None
    if not jalali.MIN_YEAR <= year <= jalali.MAX_YEAR:
        raise UsageError(f"the year must be between {jalali.MIN_YEAR} and {jalali.MAX_YEAR}")
    return year


def parse_month(text: str) -> int:
    """A month number, or the beginning of a Jalali month's name in English or Persian."""
    try:
        month = _number(text)
    except ValueError:
        wanted = text.strip().lower()
        names = [(index + 1, name.lower()) for index, name in enumerate(SOLAR_MONTHS)]
        names += [(index + 1, name) for index, name in enumerate(SOLAR_MONTHS_FA)]
        names += [(10, "dei")]
        matches = {number for number, name in names if name == wanted}
        if not matches and len(wanted) >= 2:
            matches = {number for number, name in names if name.startswith(wanted)}
        if len(matches) != 1:
            raise UsageError(f"{text!r} is not a month; use 1-12 or a name such as bahman") from None
        return matches.pop()
    if not 1 <= month <= 12:
        raise UsageError("the month must be between 1 and 12")
    return month


def _date(text: str, today: datetime.date) -> datetime.date:
    from . import formatting

    try:
        return formatting.parse_date(text, today)
    except ValueError as error:
        raise UsageError(str(error)) from None


def _city(name: str | None) -> prayer.City:
    try:
        return prayer.find_city(name) if name else prayer.default_city()
    except LookupError as error:
        raise UsageError(str(error.args[0])) from None


def _home_city(data: Data) -> prayer.City:
    """The city of the settings; a mistake in it must not stop tir."""
    try:
        return prayer.default_city()
    except LookupError as error:
        data.warn(f"TIR_CITY: {error.args[0]}; showing the times of Tehran.")
        return prayer.find_city(prayer.DEFAULT_CITY)


def _style(options: argparse.Namespace) -> str:
    return getattr(options, "style", None) or config.get("style")


def _reminders(today: datetime.date, data: Data) -> list[tuple[datetime.date, str]]:
    """Your events of the coming days (tir config reminders), as (day, title) pairs."""
    from . import events

    if not events.events_file().exists():
        return []
    reminders, problems = events.load()
    for problem in problems:
        data.warn(f"{events.events_file()}: {problem}")
    found = events.upcoming(reminders, today, int(config.get("reminders")))
    return [(date, reminder.label(date)) for date, reminder in found]


# Commands


def run_today(context: Context) -> str:
    from . import formatting

    options, data, paint, now = context.options, context.data, context.paint, context.now
    city = _home_city(data)
    tehran = city.key == prayer.DEFAULT_CITY
    if options.format:
        data.prefetch(snapshot=True, year=False, prayer_times=tehran)
        try:
            return formatting.format_today(
                options.format, data.snapshot(), now, options.persian_digits, city, data.prayer_times(city)
            )
        except ValueError as error:
            raise UsageError(str(error)) from None
    data.prefetch(
        snapshot=True, year=options.json or options.info, prayer_times=tehran and (options.json or options.info)
    )
    snapshot = data.snapshot()
    today = datetime.date(snapshot.gregorian.year, snapshot.gregorian.month, snapshot.gregorian.day)
    if options.json:
        next_holiday = holidays.next_holiday(data.year(snapshot.solar.year), today)
        return formatting.to_json(snapshot, now, next_holiday, city, data.prayer_times(city), _reminders(today, data))

    lines = render.date_lines(snapshot, paint, options.solar, options.gregorian, options.lunar)
    if options.time:
        lines.append(render.time_line(now, paint))
    if options.calendar:
        lines += ([""] if lines else []) + render.month_view(snapshot.calendar, paint, _style(options))
    if options.info:
        lines += [""] if lines else []
        lines.append(render.progress_line(today, paint))
        holiday_line = render.holiday_line(holidays.next_holiday(data.year(snapshot.solar.year), today), today, paint)
        if holiday_line:
            lines.append(holiday_line)
        key, moment = prayer.next_azan(city, now, data.prayer_times(city))
        lines.append(render.azan_line(key, moment, city.name, now, paint))
        reminders = _reminders(today, data)
        if reminders:
            lines.append(render.reminders_line(reminders[:3], today, paint))
    if options.events:
        events = snapshot.calendar.events_on(snapshot.solar.day)
        lines += ([""] if lines else []) + render.event_lines(events, paint)
    if lines:
        lines += ["", render.footer_line(snapshot.source, paint)]
    return "\n".join(lines)


def run_cal(context: Context) -> str:
    options, data, paint = context.options, context.data, context.paint
    current = jalali.date_info(context.today)
    month_text, year_text = options.month, options.year
    if month_text is not None and year_text is None and len(month_text.strip()) == 4:
        month_text, year_text = None, month_text  # "tir cal 1406"
    month = parse_month(month_text) if month_text is not None else current.month
    year = _year(year_text, current.year)
    if getattr(options, "interactive", False):
        start = context.today if (year, month) == (current.year, current.month) else jalali.to_gregorian(year, month, 1)
        return _browse(context, start)
    calendar = data.year(year).month(month)
    lines = render.month_view(calendar, paint, _style(options))
    if getattr(options, "events", False):
        lines += ["", *render.month_event_lines(calendar, paint)]
    return "\n".join([*lines, "", render.footer_line(calendar.source, paint)])


def run_year(context: Context) -> str:
    year = context.data.year(_year(context.options.year, context.data.current_year))
    lines = render.year_view(year, context.paint)
    return "\n".join([*lines, "", render.footer_line(year.source, context.paint)])


def _write(target: str, document: str, what: str) -> str:
    """Prints a calendar file ("-") or writes it; returns what to print."""
    if target == "-":
        return document.replace("\r\n", "\n").rstrip("\n")
    path = Path(target)
    try:
        path.write_text(document, encoding="utf-8", newline="")
    except OSError as error:
        raise UsageError(f"could not write {path}: {error}") from None
    return f"Wrote {what} to {path}"


def run_holidays(context: Context) -> str:
    year = context.data.year(_year(context.options.year, context.data.current_year))
    found = holidays.official_holidays(year)
    target = getattr(context.options, "ics", None)
    if target is not None:
        from . import ics

        document = ics.calendar(found, year.year, context.options.persian)
        return _write(target, document, f"the {len(found)} official holidays of {year.year}")
    lines = render.holidays_view(year, found, context.today, context.paint, _persian(context))
    return "\n".join([*lines, "", render.footer_line(year.source, context.paint)])


def run_convert(context: Context) -> str:
    date = _date(context.options.date, context.today)
    try:
        year = context.data.year(jalali.from_gregorian(date)[0])
    except ValueError as error:
        raise UsageError(str(error)) from None
    lines = render.convert_view(date, context.today, year, context.paint, getattr(context.options, "events", False))
    return "\n".join(lines)


def run_azan(context: Context) -> str:
    options, paint = context.options, context.paint
    if options.list:
        return "\n".join(render.cities_view(paint))
    date = _date(options.date, context.today) if options.date else context.today
    city = _city(options.city)
    times = context.data.prayer_times(city, date)
    from . import quick

    return "\n".join(render.prayer_view(times, context.now, paint, _persian(context), quick.terminal_width()))


def run_live(context: Context) -> str:
    from . import live

    options, data = context.options, context.data
    city = _city(options.city)
    data.prefetch(snapshot=True, year=True, prayer_times=city.key == prayer.DEFAULT_CITY)
    reminders = _reminders(context.today, data)
    if options.once:
        return "\n".join(live.frame(data, city, context.now, context.paint, data.prayer_times(city), reminders))

    def new_day(today: datetime.date) -> Data:
        return Data(today, offline=data.offline)

    live.run(data, city, context.paint, new_day, reminders=lambda today: _reminders(today, data))
    return ""


def run_greet(context: Context) -> str:
    from . import greet

    options = context.options
    if options.refresh:
        greet.refresh(context.today)
        return ""
    city = _city(options.city) if options.city else _home_city(context.data)
    return greet.run(
        context.now,
        city,
        context.paint,
        short=options.short,
        once=options.once,
        background=not options.offline,
        save=options.city is None,
    )


def run_setup(context: Context) -> str:
    from . import completion, greet, shells

    options, paint = context.options, context.paint
    wanted = [name.lower() for name in options.shells]
    for name in wanted:
        if name not in shells.SHELLS:
            raise UsageError(f"unknown shell {name!r}; tir knows {', '.join(shells.SHELLS)}")
    launch = shells.command()
    if options.show:
        blocks: list[str] = []
        for shell in wanted or shells.SHELLS:
            lines = shells.snippet(shell, launch, None if shell == "fish" else str(completion.file(shell)))
            blocks += [paint(f"# {shells.NAMES[shell]}", "title"), *lines, ""]
        return "\n".join(blocks).rstrip()
    ok = paint(paint.glyph("ok"), "good")
    if options.status:
        lines = []
        for shell in wanted or shells.SHELLS:
            path = shells.startup_file(shell)
            if path is None:
                lines.append(f"  {' '} {shells.NAMES[shell]:<19} " + paint("not installed", "note"))
            elif shells.is_installed(shells.Target(shell, path)):
                lines.append(f"  {ok} {shells.NAMES[shell]:<19} {path}")
            else:
                lines.append(f"  {' '} {shells.NAMES[shell]:<19} {path}  " + paint("(off)", "note"))
        return "\n".join(lines)
    targets = shells.detect(wanted or None)
    if not targets:
        raise UsageError("no shell was found; name one, e.g. tir setup bash (powershell, pwsh, bash, zsh or fish)")
    lines = []
    if options.remove:
        for target in targets:
            removed = shells.uninstall(target)
            completion.uninstall(target.shell)
            state = "removed" if removed else "was not set up"
            lines.append(f"  {ok if removed else ' '} {target.name:<19} {target.path}  " + paint(f"({state})", "note"))
        return "\n".join(["tir will not greet in these shells any more:", "", *lines])
    problems = []
    for target in targets:
        try:
            script = completion.install(target.shell, build_parser())
            state = shells.install(target, launch, None if target.shell == "fish" else str(script))
        except OSError as error:
            lines.append(f"  {paint('x', 'holiday')} {target.name:<19} {target.path}  ({error})")
            continue
        lines.append(f"  {ok} {target.name:<19} {target.path}  " + paint(f"({state})", "note"))
        if target.shell in ("powershell", "pwsh"):
            policy = shells.execution_policy(target.shell)
            if policy:
                problems.append(
                    f"{target.name} does not run profiles here (execution policy {policy}). Allow them with:\n"
                    "  Set-ExecutionPolicy -Scope CurrentUser RemoteSigned"
                )
    # The greeting never downloads anything: fill the cache now, for a complete first greeting.
    if not context.options.offline:
        context.data.prefetch(snapshot=True, year=True, prayer_times=True)
    preview = greet.run(context.now, _home_city(context.data), paint, once=False, background=False)
    return "\n".join(
        [
            "tir will greet you in every new terminal:",
            "",
            *lines,
            *(["", *(paint(problem, "holiday") for problem in problems)] if problems else []),
            "",
            preview,
            "",
            paint("Open a new terminal to see it. Settings: tir config. Undo: tir setup --remove", "note"),
        ]
    )


def _event_from_arguments(options: argparse.Namespace, today: datetime.date) -> Reminder:
    """The event that "tir events add" describes."""
    from . import events, formatting

    text = options.date.strip().translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
    title = " ".join(options.title).strip()
    prefix = "g:" if options.gregorian else ""
    if options.monthly:
        day = text if text.isdigit() else str(formatting.parse_date(text, today).day)
        line = f"monthly {prefix}{day} {title}"
    elif re.fullmatch(r"\d{1,2}[/.\-]\d{1,2}", text):
        line = f"yearly {prefix}{text} {title}"
    else:
        date = formatting.parse_date(text, today)
        if options.gregorian:
            full = date.isoformat()
        else:
            year, month, day_number = jalali.from_gregorian(date)
            full = f"{year}/{month:02d}/{day_number:02d}"
        line = ("yearly " if options.yearly else "") + f"{full} {title}"
    return events.parse_line(line)


def _read_source(source: str) -> str:
    """The text of a file, of an address or of the standard input ("-")."""
    if source == "-":
        return sys.stdin.read()
    if re.match(r"(?i)(https?|webcal)://", source):
        import urllib.error
        import urllib.request

        address = re.sub(r"(?i)^webcal://", "https://", source)
        request = urllib.request.Request(address, headers={"User-Agent": f"tir/{__version__} (+{__url__})"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return str(response.read().decode("utf-8-sig", errors="replace"))
        except (urllib.error.URLError, OSError, ValueError) as error:
            raise UsageError(f"could not download {source} ({error})") from None
    try:
        return Path(source).read_text(encoding="utf-8-sig", errors="replace")
    except OSError as error:
        raise UsageError(f"could not read {source}: {error.strerror or error}") from None


def _import_events(context: Context) -> str:
    from . import events, ics

    options, today = context.options, context.today
    items = ics.parse(_read_source(options.source))
    if not items:
        raise UsageError(f"{options.source} has no events (is it an iCalendar file?)")
    existing = events.load()[0] if events.events_file().exists() else []
    found, skipped = events.from_calendar(items, today, existing)
    notes = []
    if skipped["past"]:
        notes.append(f"{skipped['past']} past")
    if skipped["repeating"]:
        notes.append(f"{skipped['repeating']} repeating monthly, weekly or daily (tir cannot repeat them)")
    if skipped["known"]:
        notes.append(f"{skipped['known']} already there")
    left_out = f"; left out: {', '.join(notes)}" if notes else ""
    lines = [f"  {reminder.line()}" for reminder in found]
    if options.dry_run:
        return "\n".join([f"Would add {len(found)} of the {len(items)} events{left_out}:", *lines])
    if not found:
        return f"Nothing to add from the {len(items)} events{left_out}."
    path = events.add_many(found)
    return "\n".join([f"Added {len(found)} of the {len(items)} events to {path}{left_out}:", *lines])


def run_events(context: Context) -> str:
    from . import events

    options, paint, today = context.options, context.paint, context.today
    action = getattr(options, "action", None)
    if action == "add":
        try:
            reminder = _event_from_arguments(options, today)
        except ValueError as error:
            raise UsageError(str(error)) from None
        path = events.add(reminder)
        following = reminder.next_date(today)
        when = ""
        if following is not None:
            when = f"; next: {render.solar_text(following)} ({render.relative_days((following - today).days)})"
        return f"Added to {path}: {reminder.line()}{when}"
    if action in ("remove", "rm", "delete"):
        try:
            removed = events.remove(options.event)
        except (LookupError, ValueError) as error:
            raise UsageError(str(error)) from None
        return f"Removed: {removed.line()}"
    if action == "import":
        return _import_events(context)
    path = events.events_file()
    if options.path:
        return str(path)
    reminders, problems = events.load()
    for problem in problems:
        context.data.warn(f"{path}: {problem}")
    if options.ics is not None:
        from . import ics

        found = events.upcoming(reminders, today, 2 * 366)
        document = ics.events_calendar([(date, reminder.label(date)) for date, reminder in found])
        return _write(options.ics, document, f"{len(found)} days of your events")
    rows = []
    for number, reminder in enumerate(reminders, start=1):
        following = reminder.next_date(today)
        title = reminder.label(following) if following else reminder.title
        rows.append((number, following, title, reminder.repeat))
    rows.sort(key=lambda row: (row[1] is None, row[1] or today, row[0]))
    return "\n".join(render.events_view(rows, today, str(path), paint))


def _working_days(data: Data, start: datetime.date, end: datetime.date) -> tuple[int, list[int]] | None:
    """The days after ``start`` up to ``end`` that are not Fridays or official holidays, and the
    years whose lunar holidays are not known (only their fixed holidays are counted)."""
    if not start < end or (end - start).days > 3700:
        return None
    count = 0
    days_off: dict[int, set[tuple[int, int]]] = {}
    estimated: list[int] = []
    day = start + datetime.timedelta(days=1)
    while day <= end:
        year, month, day_number = jalali.from_gregorian(day)
        if year not in days_off:
            calendar = data.year(year)
            days_off[year] = {(holiday.month, holiday.day) for holiday in holidays.official_holidays(calendar)}
            if calendar.source != "time.ir":
                estimated.append(year)
        if day.weekday() != 4 and (month, day_number) not in days_off[year]:
            count += 1
        day += datetime.timedelta(days=1)
    return count, estimated


def run_until(context: Context) -> str:
    from . import astro, events, formatting, greet

    options, now, today, paint = context.options, context.now, context.today, context.paint
    target = " ".join(options.target).strip()
    wanted = target.lower()
    tahvil = None
    current_year = jalali.from_gregorian(today)[0]
    if wanted in OCCASIONS["nowruz"]:
        found = astro.next_tahvil(now)
        if found is None:
            raise UsageError("there is no Nowruz left in the calendar of tir")
        year, moment = found
        date, title, tahvil = jalali.nowruz(year), f"Nowruz {year}", astro.to_minute(moment)
    elif wanted in OCCASIONS["yalda"]:
        year = current_year if jalali.to_gregorian(current_year, 9, 30) >= today else current_year + 1
        date, title = jalali.to_gregorian(year, 9, 30), f"Shab-e Yalda {year}"
    elif wanted in OCCASIONS["suri"]:
        year = current_year if greet.chaharshanbe_suri(current_year) >= today else current_year + 1
        date, title = greet.chaharshanbe_suri(year), f"Chaharshanbe Suri {year}"
    else:
        try:
            date = formatting.parse_date(target, today)
            title = ""
        except ValueError:
            matches = [reminder for reminder in events.load()[0] if wanted in reminder.title.lower()]
            if not matches:
                raise UsageError(
                    f"{target!r} is not a date, an occasion (nowruz, yalda, chaharshanbe suri) or one of your events"
                ) from None
            if len(matches) > 1:
                names = ", ".join(reminder.title for reminder in matches)
                raise UsageError(f"{target!r} could be: {names}") from None
            following = matches[0].next_date(today)
            if following is None:
                raise UsageError(f"{matches[0].title!r} has passed") from None
            date, title = following, matches[0].label(following)
    counted = _working_days(context.data, today, date)
    lines = render.until_view(title, date, now, paint, counted[0] if counted else None, tahvil)
    if counted and counted[1]:
        years = ", ".join(str(year) for year in counted[1])
        lines.append(
            paint(f"Working days of {years} count the fixed holidays only (no official calendar yet).", "note")
        )
    return "\n".join(lines)


def run_age(context: Context) -> str:
    born = _date(context.options.birthday, context.today)
    if born > context.today:
        raise UsageError("the birthday is in the future")
    return "\n".join(render.age_view(born, context.today, context.paint))


def run_nowruz(context: Context) -> str:
    from . import astro

    options, now = context.options, context.now
    if options.year:
        year = _year(options.year, 0)
        moment = astro.tahvil(year)
    else:
        found = astro.next_tahvil(now)
        if found is None:
            raise UsageError("there is no Nowruz left in the calendar of tir")
        year, moment = found
    return "\n".join(render.nowruz_view(year, astro.to_minute(moment), now, context.paint))


def run_config(context: Context) -> str:
    options, paint = context.options, context.paint
    if options.path:
        return str(config.config_file())
    if options.key is None:
        saved = config.load()
        rows = []
        for item in config.SETTINGS:
            value, origin = config.get(item.key), ("set" if item.key in saved else "default")
            if item.key == "city" and os.environ.get("TIR_CITY"):
                value, origin = os.environ["TIR_CITY"], "TIR_CITY"
            choices = f": {', '.join(item.choices)}" if item.choices and item.choices != ("on", "off") else ""
            rows.append((item.key, value, origin, item.help + choices))
        return "\n".join(render.settings_view(rows, str(config.config_file()), paint))
    try:
        item = config.setting(options.key)
    except KeyError as error:
        raise UsageError(str(error.args[0])) from None
    if options.unset:
        config.save(item.key, None)
        return f"{item.key} is back to its default: {item.default}"
    if options.value is None:
        return config.get(item.key)
    try:
        path = config.save(item.key, options.value)
    except ValueError as error:
        raise UsageError(str(error)) from None
    message = f"{item.key} = {config.get(item.key)}  (saved in {path})"
    if item.key == "city" and os.environ.get("TIR_CITY"):
        message += "\nThe TIR_CITY environment variable is set too, and it comes first."
    return message


def run_doctor(context: Context) -> str:
    from . import doctor

    return "\n".join(doctor.report(context.today, context.paint, context.options.offline))


def run_fal(context: Context) -> str:
    from . import fal, quick

    if context.options.offline:
        raise UsageError("a fal comes from ganjoor.net; it needs the internet")
    try:
        ghazal = fal.fetch()
    except fal.FalError as error:
        raise UsageError(str(error)) from None
    return "\n".join(fal.view(ghazal, context.paint, quick.terminal_width()))


def _browse(context: Context, start: datetime.date) -> str:
    from . import browse, events

    city = _home_city(context.data)
    context.data.prefetch(snapshot=False, year=True, prayer_times=city.key == prayer.DEFAULT_CITY)
    reminders = events.load()[0] if events.events_file().exists() else []
    browse.run(context.data, city, context.paint, reminders, start)
    return ""


def run_browse(context: Context) -> str:
    date = context.options.date
    return _browse(context, _date(date, context.today) if date else context.today)


def run_themes(context: Context) -> str:
    from .style import THEMES, Painter

    paint = context.paint
    chosen = config.get("theme")
    dot = f" {paint.glyph('dot')} "
    lines = [paint("Themes", "title") + paint(f"{dot}tir config theme NAME", "note"), ""]
    for name, palette in THEMES.items():
        sample = Painter(palette if paint.colored else None, paint.glyphs, paint.persian)
        bar = sample(paint.glyph("bar"), "winter") + " "
        first = (
            sample("Shanbeh", "weekday")
            + " "
            + sample("12 Dey 1405", "title")
            + sample(dot + "Saturday 2 January 2027" + dot + "23 Rajab 1448", "note")
        )
        second = (
            sample("Azan-e Zohr 11:39", "title")
            + sample(" in 2h 45m" + dot, "note")
            + sample("Mab'ath", "holiday")
            + sample(" in 4 days" + dot, "note")
            + sample("Nowruz 1406", "good")
            + sample(" in 78 days", "note")
        )
        week = " ".join(
            sample(f"{day:>2}", "today_cell" if day == 12 else "holiday" if day in (16, 18) else "normal")
            for day in range(12, 19)
        )
        marker = paint(paint.glyph("ok"), "good") if name == chosen else " "
        lines += [f"{marker} {name:<9}{bar}{first}", f"{'':11}{bar}{second}", f"{'':11}  {week}", ""]
    return "\n".join(lines).rstrip()


def run_completion(context: Context) -> str:
    from . import completion

    return completion.script(context.options.shell, build_parser()).rstrip("\n")


def _persian(context: Context) -> bool:
    """Persian output: --fa, or tir config language fa."""
    return bool(getattr(context.options, "persian", False)) or config.get("language") == "fa"


def run_agenda(context: Context) -> str:
    from . import agenda, events, quick

    text = str(context.options.days).strip().translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
    if not text.isdigit() or not 1 <= int(text) <= 366:
        raise UsageError("the number of days must be between 1 and 366")
    days = int(text)
    reminders: list[events.Reminder] = []
    if events.events_file().exists():
        reminders, problems = events.load()
        for problem in problems:
            context.data.warn(f"{events.events_file()}: {problem}")
    persian = _persian(context)
    items = agenda.collect(context.data, context.today, days, reminders, context.options.occasions, persian)
    return "\n".join(agenda.view(items, context.today, days, context.paint, persian, quick.terminal_width()))


def run_prompt(context: Context) -> str:
    from . import greet, quick

    options = context.options
    if options.snippet:
        return prompts.snippet(options.snippet).rstrip("\n")
    facts = greet.build(context.now, _home_city(context.data), background=not options.offline)
    try:
        return quick.prompt_text(facts, context.now, options.format, getattr(options, "persian_digits", False))
    except KeyError as error:
        from .formatting import FORMAT_FIELDS

        names = ", ".join(name for names in FORMAT_FIELDS for name in names.split(", "))
        raise UsageError(f"unknown field {{{error.args[0]}}}; the fields are: {names}") from None
    except ValueError as error:
        raise UsageError(f"invalid format {options.format!r} ({error})") from None


def run_notify(context: Context) -> str:
    from . import notifier, notify

    options, paint = context.options, context.paint
    action = options.action
    if action == "watch":
        if sys.stdout is None:  # a program without a window (pythonw, tirw.exe)
            sys.stdout = sys.stderr = open(os.devnull, "w")  # noqa: SIM115
        if not notifier.watch():
            return "tir notify already runs."
        return ""
    if action == "test":
        persian = config.get("language") == "fa"
        message = "اعلان\u200cها کار می\u200cکنند." if persian else "Notifications work."
        try:
            notify.notify("tir", message)
        except notify.NotificationError as error:
            raise UsageError(f"no notification could be shown: {error}") from None
        return "A notification was sent; if none came up, see the notification settings of your system."
    if action == "install":
        try:
            where = notifier.install()
        except OSError as error:
            raise UsageError(f"could not set up the notifications: {error}") from None
        return "\n".join(
            [
                "tir will notify you at each azan, of your events and of tomorrow's holidays,",
                f"from every login on ({where}). It runs now too.",
                paint(
                    "Try it: tir notify test. Settings: notify_azan, notify_before, notify_events. "
                    "Undo: tir notify remove",
                    "note",
                ),
            ]
        )
    if action == "remove":
        removed = notifier.uninstall()
        return "tir no longer notifies you." if removed else "tir notify was not set up."
    if options.json:
        return notifier.status_json(context.now)
    persian = config.get("language") == "fa"
    where = notifier.installed()
    pid = notifier.running()
    ok = paint(paint.glyph("ok"), "good")
    lines = [
        f"  {ok if where else ' '} {'Starts at login':<16} " + (where or paint("no (tir notify install)", "note")),
        f"  {ok if pid else ' '} {'Running':<16} " + (f"yes (process {pid})" if pid else paint("no", "note")),
    ]
    coming = [alert for alert in notifier.today_alerts(context.now) if alert.moment > context.now]
    lines += ["", paint("Still to come today", "title") if coming else paint("Nothing more today.", "note")]
    lines += ["  " + paint.fa(notifier.describe(alert, persian)) for alert in coming]
    return "\n".join(lines)


def run_update(context: Context) -> str:
    from . import update

    try:
        newest = update.latest()
    except update.UpdateError as error:
        raise UsageError(str(error)) from None
    update.remember(newest, context.today)
    if not update.is_newer(newest):
        return f"tir {__version__} is the latest version."
    message = f"tir {newest} is out (this is tir {__version__})."
    if context.options.check:
        return message + " Install it with: tir update"
    print(message, flush=True)
    try:
        return update.install(newest)
    except update.UpdateError as error:
        raise UsageError(str(error)) from None


COMMANDS: dict[str | None, Callable[[Context], str]] = {
    None: run_today,
    "cal": run_cal,
    "month": run_cal,
    "year": run_year,
    "holidays": run_holidays,
    "holiday": run_holidays,
    "convert": run_convert,
    "conv": run_convert,
    "azan": run_azan,
    "prayer": run_azan,
    "oghat": run_azan,
    "live": run_live,
    "watch": run_live,
    "greet": run_greet,
    "hello": run_greet,
    "setup": run_setup,
    "events": run_events,
    "event": run_events,
    "reminders": run_events,
    "until": run_until,
    "countdown": run_until,
    "age": run_age,
    "nowruz": run_nowruz,
    "tahvil": run_nowruz,
    "config": run_config,
    "settings": run_config,
    "doctor": run_doctor,
    "fal": run_fal,
    "hafez": run_fal,
    "browse": run_browse,
    "themes": run_themes,
    "completion": run_completion,
    "update": run_update,
    "upgrade": run_update,
    "agenda": run_agenda,
    "upcoming": run_agenda,
    "prompt": run_prompt,
    "notify": run_notify,
}


def send_notifications(snapshot: Snapshot, quote: bool, holiday: bool) -> list[str]:
    """Shows the notifications; returns the warnings to print."""
    from . import notify

    messages = []
    if quote:
        messages.append(notify.quote_notification(snapshot))
    if holiday:
        messages.append(notify.holiday_notification(snapshot))
    for message in messages:
        if message is None:
            continue
        title, text = message
        try:
            notify.notify(title, text, notify.display_time_ms(text))
        except notify.NotificationError as error:
            return [f"Notification skipped: {error} (use -q and -H, or tir config notifications off)."]
    return []


def main(
    argv: list[str] | None = None,
    now: datetime.datetime | None = None,
) -> int:
    """Runs tir; ``now`` replaces the current time (for tests and screenshots)."""
    parser = build_parser()
    options = parser.parse_args(argv)
    if options.about:
        print(ABOUT)
        return 0

    prepare_output()
    now = now or datetime.datetime.now()
    plain = options.json or options.format or (options.command in ("events", "event", "reminders") and options.ics)
    paint = painter(
        options.color and not plain, not options.ascii, theme=config.get("theme"), persian=config.get("persian")
    )
    data = Data(now.date(), offline=options.offline, refresh=options.update_cache)
    context = Context(options, data, paint, now)
    try:
        output = COMMANDS[options.command](context)
        for warning in data.warnings:
            print(paint(warning, "note"), file=sys.stderr)
        if output:
            print(output)
        if options.command is None and not (options.json or options.format) and config.is_on("notifications"):
            for warning in send_notifications(data.snapshot(), options.quote, options.holidays):
                print(paint(warning, "note"), file=sys.stderr)
        sys.stdout.flush()
    except UsageError as error:
        print(f"tir: error: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print()
        return 130
    except BrokenPipeError:
        # The reader of the output went away, e.g. "tir year | head".
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        return 0
    except Exception:
        print("tir: unexpected error. Please report it with the details below at", file=sys.stderr)
        print("  " + __issues_url__, file=sys.stderr)
        print(file=sys.stderr)
        traceback.print_exc()
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
