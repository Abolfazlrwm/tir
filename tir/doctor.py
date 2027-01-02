"""``tir doctor``: what tir sees on this computer, to check a setup or to report a problem."""

from __future__ import annotations

import datetime
import os
import platform
import time

from . import __version__, cache, config, events, jalali, prayer, shells
from .style import Painter, supports_unicode, use_colors


def _terminal_size() -> str:
    try:
        size = os.get_terminal_size()
    except (AttributeError, OSError, ValueError):
        return "not a terminal"
    return f"{size.columns}x{size.lines}"


def _reach_timeir() -> str:
    from . import timeir

    started = time.perf_counter()
    try:
        timeir.fetch_page(timeout=10)
    except timeir.TimeIrError as error:
        return f"not reachable ({error})"
    return f"reachable ({time.perf_counter() - started:.1f} s)"


def _latest() -> str:
    from . import update

    try:
        newest = update.latest()
    except update.UpdateError as error:
        return f"the latest version is not known ({error})"
    if update.is_newer(newest):
        return f"tir {newest} is out: tir update"
    return "the latest"


def report(today: datetime.date, paint: Painter, offline: bool = False) -> list[str]:
    """The lines of the report; ``offline`` skips the test of time.ir."""
    dot = f"  {paint.glyph('dot')}  "
    system = f"{platform.system()} {platform.release()} ({platform.machine()})"
    rows = [("tir", f"{__version__}{dot}Python {platform.python_version()}{dot}{system}")]

    settings_file = config.config_file()
    rows.append(("Settings", f"{settings_file}" + ("" if settings_file.exists() else "  (none yet)")))

    reminders, problems = events.load()
    events_file = events.events_file()
    found = f"{len(reminders)} events" + (f", {len(problems)} lines not understood" if problems else "")
    rows.append(("Events", f"{events_file}{dot}{found}" if events_file.exists() else f"{events_file}  (none yet)"))

    year = jalali.from_gregorian(today)[0]
    saved = cache.load_saved(f"year-{year}")
    when = f"calendar of {year} saved on {saved[0]:%d %b %Y}" if saved else f"calendar of {year} not saved yet"
    rows.append(("Cache", f"{cache.cache_dir()}{dot}{when}"))

    if os.environ.get("TIR_CITY"):
        origin = "from TIR_CITY"
    elif "city" in config.load():
        origin = "from the settings"
    else:
        origin = "default"
    try:
        city = f"{prayer.default_city().name} ({origin})"
    except LookupError as error:
        city = paint(f"{error.args[0]} ({origin})", "holiday")
    rows.append(("City", city))

    language = "Persian" if config.get("language") == "fa" else "English"
    from .persian import terminal_mode

    mode = "tir writes it right to left" if terminal_mode(config.get("persian")) == "visual" else "as it is"
    rows.append(("Language", f"{language}{dot}Persian text: {mode} (tir config persian)"))

    colors = "yes" if use_colors(True) else "no"
    unicode = "yes" if supports_unicode() else "no"
    rows.append(("Terminal", f"colors {colors}{dot}Unicode {unicode}{dot}{_terminal_size()}"))

    from . import notifier

    pid = notifier.running()
    if notifier.installed():
        state = paint("on", "good") + (f"{dot}running (process {pid})" if pid else f"{dot}not running now")
    else:
        state = paint("off", "note") + f"{dot}tir notify install"
    rows.append(("Notifications", state))

    for shell in shells.SHELLS:
        path = shells.startup_file(shell)
        if path is not None and not shells.is_installed(shells.Target(shell, path)) and not shells.in_use(shell):
            continue  # e.g. bash on Windows
        if path is None:
            state = paint("not installed", "note")
        elif shells.is_installed(shells.Target(shell, path)):
            state = paint("greets", "good") + f"  {path}"
        else:
            state = paint("off", "note") + f"  {path}"
        rows.append((shells.NAMES[shell], state))

    if not offline:
        rows.append(("time.ir", _reach_timeir()))
        rows.append(("Version", _latest()))
    width = max(len(label) for label, _ in rows) + 2
    return [paint(label.ljust(width), "label") + value for label, value in rows]
