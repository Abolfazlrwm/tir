"""The quick path of ``tir greet``: today's greeting from the facts saved for the day.

A new terminal must open at once, so this module loads almost nothing. The facts of the day
(the dates, the holidays, the prayer times, your events) are worked out by the full program
once a day, or again when the settings, the events or the cache change, and saved with
``marshal``. Here, only the countdowns are added before the lines are printed.
"""

from __future__ import annotations

import datetime
import marshal
import os
import sys

from . import __version__, locations
from .style import Painter, painter, prepare_output

TYPE_CHECKING = False
if TYPE_CHECKING:
    from typing import Any

FACTS_VERSION = 1
FACTS_FILE = "greeting.bin"
GREETED_FILE = "greeted.stamp"
OPTIONS = frozenset(("-1", "--short", "--once", "-C", "--color", "--ascii"))


def _mtime(path: str) -> int:
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return 0


def signature(today: datetime.date) -> list[object]:
    """What the facts of the day depend on: the day, the city, the settings, the events, the cache."""
    newest = 0
    try:
        with os.scandir(locations.cache_folder()) as entries:
            for entry in entries:
                if entry.name.endswith(".json") and entry.name.startswith(("year-", "prayer-")):
                    newest = max(newest, entry.stat().st_mtime_ns)
    except OSError:
        pass
    config = locations.config_folder()
    return [
        FACTS_VERSION,
        __version__,
        sys.version,
        today.isoformat(),
        os.environ.get("TIR_CITY", ""),
        _mtime(os.path.join(config, "config.ini")),
        _mtime(os.path.join(config, "events.txt")),
        newest,
    ]


def load(today: datetime.date) -> dict[str, Any] | None:
    """The facts saved for today, when nothing they depend on has changed since."""
    try:
        with open(os.path.join(locations.cache_folder(), FACTS_FILE), "rb") as stream:
            facts = marshal.load(stream)
    except (OSError, EOFError, ValueError, TypeError):
        return None
    if not isinstance(facts, dict) or facts.get("signature") != signature(today):
        return None
    return facts


def save(facts: dict[str, Any]) -> None:
    folder = locations.cache_folder()
    target = os.path.join(folder, FACTS_FILE)
    temporary = target + ".tmp"
    try:
        os.makedirs(folder, exist_ok=True)
        with open(temporary, "wb") as stream:
            marshal.dump(facts, stream)
        os.replace(temporary, target)
    except (OSError, ValueError):
        pass


def read_stamp(name: str) -> str:
    try:
        with open(os.path.join(locations.cache_folder(), name), encoding="ascii") as stream:
            return stream.read().strip()
    except (OSError, UnicodeDecodeError):
        return ""


def write_stamp(name: str, value: str) -> bool:
    folder = locations.cache_folder()
    try:
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, name), "w", encoding="ascii") as stream:
            stream.write(value)
    except OSError:
        return False
    return True


# Countdowns


def duration(delta: datetime.timedelta, seconds: bool = False) -> str:
    """e.g. "4h 40m", or "4h 40m 12s" with the seconds."""
    total = max(0, int(delta.total_seconds()))
    hours, rest = divmod(total, 3600)
    minutes, rest = divmod(rest, 60)
    if seconds:
        return f"{hours}h {minutes:02d}m {rest:02d}s" if hours else f"{minutes}m {rest:02d}s"
    return f"{hours}h {minutes:02d}m" if hours else f"{minutes}m"


def days_duration(delta: datetime.timedelta) -> str:
    """e.g. "12d 3h 20m"."""
    minutes = max(0, int(delta.total_seconds()) // 60)
    days, minutes = divmod(minutes, 24 * 60)
    hours, minutes = divmod(minutes, 60)
    return f"{days}d {hours}h {minutes:02d}m" if days else f"{hours}h {minutes:02d}m"


def _clock(day: datetime.date, text: str) -> datetime.datetime:
    hour, minute = text.split(":")
    return datetime.datetime.combine(day, datetime.time(int(hour), int(minute)))


def next_time(facts: dict[str, Any], now: datetime.datetime) -> list[list[str]]:
    """The next azan, or the Iftar and the end of Sahar in Ramadan."""
    today, tomorrow = now.date(), now.date() + datetime.timedelta(days=1)
    times = facts["times"]
    fasting_today, fasting_tomorrow = facts["ramadan"]
    fajr = _clock(today, times["today"]["fajr"][1])
    maghrib = _clock(today, times["today"]["maghrib"][1])
    name, moment = times["tomorrow"]["fajr"][0], _clock(tomorrow, times["tomorrow"]["fajr"][1])
    if fasting_today and now < fajr:
        name, moment = "Sahar until", fajr
    elif fasting_today and now < maghrib:
        name, moment = "Iftar", maghrib
    elif fasting_tomorrow and now >= maghrib:
        name = "Sahar until"
    else:
        for key in ("fajr", "dhuhr", "maghrib"):
            label, text = times["today"][key]
            if _clock(today, text) > now:
                name, moment = label, _clock(today, text)
                break
    return [[f"{name} {moment:%H:%M}", "title"], [" in " + duration(moment - now), "note"]]


def tahvil(facts: dict[str, Any], now: datetime.datetime) -> list[list[str]]:
    moment = datetime.datetime.fromisoformat(facts["tahvil"])
    if moment <= now:
        return [["Sal-e no mobarak!", "good"]]
    return [[f"Tahvil-e Sal {moment:%H:%M}", "good"], [" in " + days_duration(moment - now), "note"]]


def render(
    facts: dict[str, Any], now: datetime.datetime, paint: Painter, short: bool = False, width: int = 80
) -> list[str]:
    """The lines of the greeting; the last parts of a line are left out when it is too wide."""
    bar = paint(paint.glyph("bar"), facts["bar"]) + " "
    room = width - len(paint.glyph("bar")) - 2
    dot = paint.glyph("dot")
    separator = " " + paint(dot, "note") + " "
    lines = []
    for line in [facts["short_line"]] if short else facts["lines"]:
        parts = [
            next_time(facts, now) if part == "azan" else tahvil(facts, now) if part == "tahvil" else part
            for part in line
        ]
        parts = [[[paint.fa(text), style] for text, style in part] for part in parts]
        lengths = [sum(len(text) for text, _ in part) for part in parts]
        while len(parts) > 1 and sum(lengths) + (len(dot) + 2) * (len(parts) - 1) > room:
            parts.pop()
            lengths.pop()
        lines.append(bar + separator.join("".join(paint(text, style) for text, style in part) for part in parts))
    return lines


def terminal_width(default: int = 80) -> int:
    """The width of the terminal; without one, $COLUMNS or ``default``."""
    try:
        return os.get_terminal_size(sys.stdout.fileno()).columns or default
    except (AttributeError, OSError, ValueError):
        pass
    columns = os.environ.get("COLUMNS", "")
    return int(columns) if columns.isdigit() and int(columns) > 0 else default


def main(arguments: list[str]) -> int | None:
    """Prints the greeting when today's facts are saved; None when the full program must run."""
    if any(argument not in OPTIONS for argument in arguments):
        return None
    now = datetime.datetime.now()
    facts = load(now.date())
    if facts is None:
        return None
    today = now.date().isoformat()
    once = "--once" in arguments or bool(facts.get("once"))
    if once and read_stamp(GREETED_FILE) == today:
        return 0
    prepare_output()
    paint = painter(
        "-C" not in arguments and "--color" not in arguments,
        "--ascii" not in arguments,
        theme=str(facts.get("theme", "default")),
        persian=str(facts.get("persian", "auto")),
    )
    short = "-1" in arguments or "--short" in arguments or bool(facts.get("short"))
    try:
        text = "\n".join(render(facts, now, paint, short, terminal_width()))
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        return None  # facts of an unexpected shape: the full program writes them again
    print(text)
    if once:
        write_stamp(GREETED_FILE, today)
    return 0
