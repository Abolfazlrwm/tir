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

from . import __version__, i18n, locations
from .style import Painter, painter, prepare_output

TYPE_CHECKING = False
if TYPE_CHECKING:
    from typing import Any

FACTS_VERSION = 2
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
                if entry.name.endswith(".json") and entry.name.startswith(("year-", "prayer-", "poem")):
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


def next_azan(facts: dict[str, Any], now: datetime.datetime) -> tuple[str, datetime.datetime]:
    """The key of the next azan ("fajr", "dhuhr" or "maghrib") and its moment."""
    today, tomorrow = now.date(), now.date() + datetime.timedelta(days=1)
    times = facts["times"]
    for key in ("fajr", "dhuhr", "maghrib"):
        moment = _clock(today, times["today"][key][1])
        if moment > now:
            return key, moment
    return "fajr", _clock(tomorrow, times["tomorrow"]["fajr"][1])


def next_time(facts: dict[str, Any], now: datetime.datetime) -> list[list[str]]:
    """The next azan, or the Iftar and the end of Sahar in Ramadan."""
    persian = facts.get("language") == "fa"
    today = now.date()
    times = facts["times"]
    fasting_today, fasting_tomorrow = facts["ramadan"]
    fajr = _clock(today, times["today"]["fajr"][1])
    maghrib = _clock(today, times["today"]["maghrib"][1])
    sahar, iftar = ("سحر تا", "افطار") if persian else ("Sahar until", "Iftar")
    key, moment = next_azan(facts, now)
    name = times["today" if moment.date() == today else "tomorrow"][key][0]
    if fasting_today and now < fajr:
        name, moment = sahar, fajr
    elif fasting_today and now < maghrib:
        name, moment = iftar, maghrib
    elif fasting_tomorrow and now >= maghrib:
        name = sahar
    if persian:
        clock = i18n.digits(f"{moment:%H:%M}")
        return [[f"{name} {clock}", "title"], ["، " + i18n.later(i18n.duration(moment - now)), "note"]]
    return [[f"{name} {moment:%H:%M}", "title"], [" in " + duration(moment - now), "note"]]


def tahvil(facts: dict[str, Any], now: datetime.datetime) -> list[list[str]]:
    persian = facts.get("language") == "fa"
    moment = datetime.datetime.fromisoformat(facts["tahvil"])
    if moment <= now:
        return [["سال نو مبارک!" if persian else "Sal-e no mobarak!", "good"]]
    if persian:
        clock = i18n.digits(f"{moment:%H:%M}")
        return [[f"تحویل سال {clock}", "good"], ["، " + i18n.later(i18n.days_duration(moment - now)), "note"]]
    return [[f"Tahvil-e Sal {moment:%H:%M}", "good"], [" in " + days_duration(moment - now), "note"]]


def _line(
    parts: list[list[list[str]]],
    paint: Painter,
    width: int,
    bar: str,
    right_to_left: bool,
    align_right: bool | None = None,
) -> str:
    """A line of parts of [text, style]; the last parts are left out when it is too wide.

    A right-to-left line on a terminal that cannot write right to left is laid out here: its
    parts and their pieces go from right to left, and with ``align_right`` (the default for such
    lines) it ends at the right with the bar.
    """
    align_right = right_to_left if align_right is None else align_right
    dot = paint.glyph("dot")
    separator = " " + paint(dot, "note") + " "
    gap = len(dot) + 2
    room = width - len(paint.glyph("bar")) - 2
    parts = [[[paint.fa(text), style] for text, style in part] for part in parts]
    lengths = [sum(len(text) for text, _ in part) for part in parts]
    while len(parts) > 1 and sum(lengths) + gap * (len(parts) - 1) > room:
        parts.pop()
        lengths.pop()
    visual = right_to_left and paint.persian == "visual"
    if visual:
        parts = [list(reversed(part)) for part in reversed(parts)]
    body = separator.join("".join(paint(text, style) for text, style in part) for part in parts)
    if not (visual and align_right):
        return paint(paint.glyph("bar"), bar) + " " + body
    used = sum(lengths) + gap * (len(parts) - 1)
    padding = max(0, width - 1 - used - 1 - len(paint.glyph("bar_end")))
    return " " * padding + body + " " + paint(paint.glyph("bar_end"), bar)


def poem_line(poem: list[str], paint: Painter, width: int, bar: str, right_to_left: bool) -> str:
    """The couplet of the day on one line, or its first half when the terminal is narrow."""
    first, second = poem
    poet = [" " + paint.glyph("dash") + " حافظ", "note"]
    for verse in (f"{first}  {paint.glyph('dot')}  {second}", first):
        part = [[verse, "accent"], poet]
        if len(paint.fa(verse)) + len(poet[0]) + len(paint.glyph("bar")) + 2 <= width:
            return _line([part], paint, width, bar, right_to_left=True, align_right=right_to_left)
    return ""


def render(
    facts: dict[str, Any], now: datetime.datetime, paint: Painter, short: bool = False, width: int = 80
) -> list[str]:
    """The lines of the greeting; the last parts of a line are left out when it is too wide."""
    right_to_left = facts.get("language") == "fa"
    lines = []
    for line in [facts["short_line"]] if short else facts["lines"]:
        parts = [
            next_time(facts, now) if part == "azan" else tahvil(facts, now) if part == "tahvil" else part
            for part in line
        ]
        lines.append(_line(parts, paint, width, facts["bar"], right_to_left))
    poem = facts.get("poem")
    if poem and not short:
        verse = poem_line(poem, paint, width, facts["bar"], right_to_left)
        if verse:
            lines.append(verse)
    return lines


# tir prompt: today's date for the prompt of a shell


def prompt_fields(facts: dict[str, Any], now: datetime.datetime) -> dict[str, Any]:
    """The fields of tir prompt: those of the day (see tir -f), the time and the next azan."""
    values = dict(facts["fields"])
    key, moment = next_azan(facts, now)
    english, persian = facts["azan_names"][key]
    values.update(
        {
            "time": f"{now:%H:%M}",
            "hour": now.hour,
            "minute": now.minute,
            "azan": persian if facts.get("language") == "fa" else english,
            "azan_en": english,
            "azan_fa": persian,
            "azan_time": f"{moment:%H:%M}",
            "azan_in": duration(moment - now),
            "city": facts.get("city_name", ""),
        }
    )
    return values


def prompt_text(
    facts: dict[str, Any], now: datetime.datetime, template: str | None = None, persian_digits: bool = False
) -> str:
    """The text of tir prompt; raises KeyError for an unknown field and ValueError for a wrong format."""
    persian = facts.get("language") == "fa"
    template = template or ("{jd} {jmonth_fa}" if persian else "{jd} {jmonth}")
    try:
        text = template.format_map(prompt_fields(facts, now))
    except (IndexError, TypeError, AttributeError) as error:
        raise ValueError(str(error)) from error
    if persian or persian_digits:
        text = i18n.digits(text)
    # The prompt is written to a terminal by the shell: its Persian must suit that terminal.
    from .persian import display, terminal_mode

    return display(text, terminal_mode(str(facts.get("persian", "auto"))))


def prompt(arguments: list[str]) -> int | None:
    """Prints tir prompt from the facts saved for today; None when the full program must run."""
    template: str | None = None
    persian_digits = False
    for argument in arguments:
        if argument in ("-p", "--persian-digits"):
            persian_digits = True
        elif argument.startswith("-") or template is not None:
            return None
        else:
            template = argument
    now = datetime.datetime.now()
    facts = load(now.date())
    if facts is None:
        return None
    try:
        text = prompt_text(facts, now, template, persian_digits)
    except (KeyError, ValueError):
        return None  # the full program explains the mistake
    prepare_output()
    print(text)
    return 0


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
