"""The ``tir`` command."""

from __future__ import annotations

import argparse
import contextlib
import datetime
import os
import sys
import traceback
from collections.abc import Callable
from dataclasses import dataclass

from . import (
    __issues_url__,
    __original_url__,
    __url__,
    __version__,
    formatting,
    holidays,
    jalali,
    notify,
    prayer,
    render,
)
from .data import Data
from .model import SOLAR_MONTHS, SOLAR_MONTHS_FA, Snapshot
from .style import Painter, painter

ABOUT = f"""\
tir {__version__}: Iran's calendar in your terminal, powered by https://www.time.ir

Today's Jalali, Gregorian and Hijri dates, the calendar of any month with its official
holidays, the whole year, a holiday countdown, date conversion and the prayer times of
the capitals of the provinces. Works on Linux, macOS and Windows, with no dependencies.

Project page:  {__url__}
Based on the original tir by Pouriya Jahanbakhsh: {__original_url__}
"""

DESCRIPTION = """\
Iran's calendar in your terminal: today's Jalali, Gregorian and Hijri dates, this month's
calendar with its official holidays, and more. Powered by https://www.time.ir.
"""

EPILOG = """\
commands:
  tir                       today: dates, calendar, year progress, next holiday
  tir cal [MONTH] [YEAR]    a month: tir cal, tir cal 11, tir cal bahman 1406
  tir year [YEAR]           the twelve months of a year
  tir holidays [YEAR]       the official holidays of a year, with a countdown
  tir convert DATE          1405/10/10 <-> 2026-12-31; also today, tomorrow, +10
  tir azan [CITY]           prayer times (Oghat-e Shar'i) of the province capitals

examples:
  tir -q -H                 no desktop notifications
  tir --style classic       the calendar of the original tir
  tir -f "{weekday_fa} {jd} {jmonth_fa}" -p
                            one line for a status bar: پنج‌شنبه ۱۰ دی
  tir --json                today's data for scripts
  tir azan shiraz           prayer times of Shiraz

Run "tir COMMAND -h" for the options of a command.
"""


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
    add("-i", "--info", action="store_false", help="do not show the year progress and the next holiday")
    add("-e", "--events", action="store_true", help="show today's events and occasions")
    add("-q", "--quote", action="store_false", help="do not show the quote of the day as a notification")
    add("-H", "--holidays", action="store_false", help="do not notify when tomorrow or the day after is a holiday")
    add("--style", choices=render.STYLES, default="modern", help="the look of the calendar (default: modern)")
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
    azan.add_argument("city", nargs="?", help="city in English or Persian (default: $TIR_CITY or Tehran)")
    azan.add_argument("-d", "--date", help="another day: 1405/10/20, 2027-01-10, tomorrow or +N")
    azan.add_argument("--list", action="store_true", help="list the cities and exit")
    azan.add_argument(
        "--fa", dest="persian", action="store_true", default=argparse.SUPPRESS, help="Persian names of the prayer times"
    )
    _add_common_options(azan, main=False)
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
    try:
        return formatting.parse_date(text, today)
    except ValueError as error:
        raise UsageError(str(error)) from None


# Commands


def run_today(context: Context) -> str:
    options, data, paint, now = context.options, context.data, context.paint, context.now
    if options.format:
        snapshot = data.snapshot()
        try:
            return formatting.format_today(options.format, snapshot, now, options.persian_digits)
        except ValueError as error:
            raise UsageError(str(error)) from None
    data.prefetch(snapshot=True, year=options.json or options.info)
    snapshot = data.snapshot()
    today = datetime.date(snapshot.gregorian.year, snapshot.gregorian.month, snapshot.gregorian.day)
    if options.json:
        return formatting.to_json(snapshot, now, holidays.next_holiday(data.year(snapshot.solar.year), today))

    lines = render.date_lines(snapshot, paint, options.solar, options.gregorian, options.lunar)
    if options.time:
        lines.append(render.time_line(now, paint))
    if options.calendar:
        lines += ([""] if lines else []) + render.month_view(snapshot.calendar, paint, options.style)
    if options.info:
        lines += [""] if lines else []
        lines.append(render.progress_line(today, paint))
        holiday_line = render.holiday_line(holidays.next_holiday(data.year(snapshot.solar.year), today), today, paint)
        if holiday_line:
            lines.append(holiday_line)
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
    calendar = data.year(year).month(month)
    lines = render.month_view(calendar, paint, getattr(options, "style", "modern"))
    if getattr(options, "events", False):
        lines += ["", *render.month_event_lines(calendar, paint)]
    return "\n".join([*lines, "", render.footer_line(calendar.source, paint)])


def run_year(context: Context) -> str:
    year = context.data.year(_year(context.options.year, context.data.current_year))
    lines = render.year_view(year, context.paint)
    return "\n".join([*lines, "", render.footer_line(year.source, context.paint)])


def run_holidays(context: Context) -> str:
    year = context.data.year(_year(context.options.year, context.data.current_year))
    lines = render.holidays_view(
        year, holidays.official_holidays(year), context.today, context.paint, context.options.persian
    )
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
    try:
        city = prayer.find_city(options.city or os.environ.get("TIR_CITY") or "tehran")
    except LookupError as error:
        raise UsageError(str(error.args[0])) from None
    times = context.data.official_prayer_times() if city.key == "tehran" and date == context.today else None
    if times is None:
        times = prayer.compute(city, date)
    return "\n".join(render.prayer_view(times, context.now, paint, options.persian))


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
}


def send_notifications(snapshot: Snapshot, quote: bool, holiday: bool) -> list[str]:
    """Shows the notifications; returns the warnings to print."""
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
            return [f"Notification skipped: {error} (use -q and -H to turn notifications off)."]
    return []


def _prepare_output() -> None:
    # Never fail on characters that the output encoding cannot represent.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            with contextlib.suppress(ValueError, OSError):
                reconfigure(errors="replace")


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

    _prepare_output()
    now = now or datetime.datetime.now()
    paint = painter(options.color and not (options.json or options.format), not options.ascii)
    data = Data(now.date(), offline=options.offline, refresh=options.update_cache)
    context = Context(options, data, paint, now)
    try:
        output = COMMANDS[options.command](context)
        for warning in data.warnings:
            print(paint(warning, "note"), file=sys.stderr)
        if output:
            print(output)
        if options.command is None and not (options.json or options.format):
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
