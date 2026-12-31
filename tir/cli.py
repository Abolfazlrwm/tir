"""The ``tir`` command."""

from __future__ import annotations

import argparse
import datetime
import os
import sys
import traceback
from typing import List, Optional, Tuple

from . import __issues_url__, __original_url__, __url__, __version__, cache, jalali, notify, timeir
from .model import Snapshot
from .render import THEME, Painter, render

ABOUT = """\
tir {version}: the Iranian calendar of https://www.time.ir in your terminal.

Shows today's Jalali (solar), Gregorian and Hijri (lunar) dates, this month's calendar
with its holidays, today's events, and the quote of the day as a desktop notification.

Project page:      {url}
Based on the original tir by Pouriya Jahanbakhsh: {original}
""".format(version=__version__, url=__url__, original=__original_url__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tir",
        description="Show today's Jalali, Gregorian and Hijri dates and this month's calendar, "
        "powered by https://www.time.ir.",
        epilog="Example: 'tir -q -H' shows everything without desktop notifications.",
    )
    add = parser.add_argument
    add("-s", "--solar", action="store_false", help="do not show the solar (Jalali) date")
    add("-g", "--gregorian", action="store_false", help="do not show the Gregorian date")
    add("-l", "--lunar", action="store_false", help="do not show the lunar Hijri (Qamari) date")
    add("-c", "--calendar", action="store_false", help="do not show the calendar")
    add("-t", "--time", action="store_false", help="do not show the time")
    add("-C", "--color", action="store_false", help="do not use colors")
    add("-q", "--quote", action="store_false", help="do not show the quote of the day as a notification")
    add("-H", "--holidays", action="store_false", help="do not notify when tomorrow or the day after is a holiday")
    add("-e", "--events", action="store_true", help="show today's events and occasions")
    add("-o", "--offline", action="store_true", help="do not connect to time.ir; compute the calendar locally")
    add("-u", "--update-cache", action="store_true", help="download today's data again even if it is cached")
    add("-a", "--about", action="store_true", help="show the program's description and exit")
    add("-V", "--version", action="version", version="tir " + __version__)
    return parser


def _enable_windows_ansi() -> bool:
    """Turns on ANSI escape codes in a Windows console; False when that is not possible."""
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = wintypes.DWORD()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        enable_virtual_terminal_processing = 0x0004
        if mode.value & enable_virtual_terminal_processing:
            return True
        return bool(kernel32.SetConsoleMode(handle, mode.value | enable_virtual_terminal_processing))
    except (AttributeError, OSError, ImportError):
        return False


def use_colors(wanted: bool, stream=None) -> bool:
    """Colors are used in a terminal unless NO_COLOR is set; FORCE_COLOR forces them."""
    stream = stream or sys.stdout
    if not wanted or os.environ.get("NO_COLOR"):
        return False
    forced = bool(os.environ.get("FORCE_COLOR"))
    if not forced:
        is_terminal = getattr(stream, "isatty", lambda: False)()
        if not is_terminal or os.environ.get("TERM") == "dumb":
            return False
    if os.name == "nt":
        return _enable_windows_ansi() or forced
    return True


def load_snapshot(
    today: datetime.date, offline: bool = False, refresh: bool = False
) -> Tuple[Snapshot, Optional[str]]:
    """Returns today's data and, when time.ir could not be used, a warning."""
    if offline:
        return jalali.offline_snapshot(today), None
    if not refresh:
        cached = cache.load(today)
        if cached is not None:
            return cached, None
    try:
        snapshot = timeir.fetch_snapshot()
    except timeir.TimeIrUnavailable as error:
        warning = "time.ir is not reachable: {}. Showing the offline calendar.".format(error)
        return jalali.offline_snapshot(today), warning
    except timeir.TimeIrFormatError as error:
        warning = (
            "Could not read the page of time.ir ({}). Showing the offline calendar. "
            "If this keeps happening, please report it: {}".format(error, __issues_url__)
        )
        return jalali.offline_snapshot(today), warning
    cache.save(snapshot, today)
    return snapshot, None


def send_notifications(snapshot: Snapshot, quote: bool, holidays: bool) -> List[str]:
    """Shows the notifications; returns the warnings to print."""
    messages = []
    if quote:
        messages.append(notify.quote_notification(snapshot))
    if holidays:
        messages.append(notify.holiday_notification(snapshot))
    for message in messages:
        if message is None:
            continue
        title, text = message
        try:
            notify.notify(title, text, notify.display_time_ms(text))
        except notify.NotificationError as error:
            return ["Notification skipped: {} (use -q and -H to turn notifications off).".format(error)]
    return []


def _prepare_output() -> None:
    # Never fail on characters that the output encoding cannot represent.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(errors="replace")
            except (ValueError, OSError):
                pass


def main(argv: Optional[List[str]] = None) -> int:
    options = build_parser().parse_args(argv)
    if options.about:
        print(ABOUT)
        return 0

    _prepare_output()
    paint = Painter(THEME if use_colors(options.color) else None)
    try:
        today = datetime.date.today()
        snapshot, warning = load_snapshot(today, options.offline, options.update_cache)
        if warning:
            print(paint(warning, "note"), file=sys.stderr)
        output = render(
            snapshot,
            datetime.datetime.now(),
            paint,
            solar=options.solar,
            gregorian=options.gregorian,
            hijri=options.lunar,
            time=options.time,
            calendar=options.calendar,
            events=options.events,
        )
        if output:
            print(output)
        for notification_warning in send_notifications(snapshot, options.quote, options.holidays):
            print(paint(notification_warning, "note"), file=sys.stderr)
    except KeyboardInterrupt:
        print()
        return 130
    except Exception:
        print("tir: unexpected error. Please report it with the details below at", file=sys.stderr)
        print("  " + __issues_url__, file=sys.stderr)
        print(file=sys.stderr)
        traceback.print_exc()
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
