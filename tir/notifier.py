"""``tir notify``: notifications at their time, even when no terminal is open.

A small background program, ``tir notify watch``, shows a notification at each azan of your city
(a few minutes before it with ``tir config notify_before``), your events of the day in the
morning and tomorrow's holiday in the evening. ``tir notify install`` starts it at every login
(the registry on Windows, a launch agent on macOS, an autostart entry on Linux desktops) and right
away; ``tir notify remove`` stops it and undoes that. It reads only what tir already saved, and
never waits for the network.
"""

from __future__ import annotations

import contextlib
import datetime
import json
import os
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from . import astro, cache, config, data, events, greet, holidays, i18n, jalali, locations, notify, prayer
from .model import YearCalendar

MORNING = datetime.time(9, 0)  # your events of the day
EVENING = datetime.time(20, 0)  # tomorrow's holiday
GRACE = datetime.timedelta(minutes=20)  # older notifications are dropped (after a sleep, say)
LABEL = "io.github.abolfazlrwm.tir.notify"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "tir notifications"
PID_FILE = "notify.pid"
SENT = "notify-sent"
RAMADAN = 9


@dataclass(frozen=True)
class Alert:
    moment: datetime.datetime
    key: str  # the same alert is shown once a day
    title: str
    message: str


def _tomorrow_holiday(year: YearCalendar | None, today: datetime.date, persian: bool) -> str:
    tomorrow = today + datetime.timedelta(days=1)
    number = jalali.from_gregorian(tomorrow)[0]
    calendar = year if year is not None and year.year == number else jalali.year_calendar(number)
    for holiday in holidays.official_holidays(calendar):
        if holiday.date == tomorrow:
            return greet.holiday_label(holiday, persian) or ("تعطیل" if persian else "holiday")
    return ""


def alerts(
    today: datetime.date,
    city: prayer.City,
    year: YearCalendar | None,
    times: prayer.PrayerTimes,
    reminders: Sequence[events.Reminder] = (),
    persian: bool = False,
    before: int = 0,
    azan: bool = True,
    day_events: bool = True,
) -> list[Alert]:
    """The notifications of a day, in order."""
    found: list[Alert] = []
    if azan:
        hijri = greet.hijri_date(year, today)
        fasting = hijri is not None and hijri[1] == RAMADAN
        place = city.name_fa if persian else city.name
        for key in prayer.AZANS:
            hour, minute = (int(part) for part in times.times[key].split(":"))
            moment = datetime.datetime.combine(today, datetime.time(hour, minute))
            name = prayer.label(key, persian)
            if fasting and key == "maghrib":
                name = "افطار" if persian else "Iftar"
            elif fasting and key == "fajr":
                name = "پایان سحر" if persian else "End of Sahar"
            message = i18n.digits(f"{moment:%H:%M} به افق {place}") if persian else f"{moment:%H:%M} in {place}"
            if before:
                moment -= datetime.timedelta(minutes=before)
                name += i18n.digits(f"، {before} دقیقه دیگر") if persian else f" in {before} minutes"
            found.append(Alert(moment, f"azan-{key}", name, message))
    if day_events:
        titles = [reminder.label(today) for _, reminder in events.upcoming(reminders, today, 0)]
        if titles:
            title = "رویدادهای امروز" if persian else "Today"
            message = "\n".join(i18n.digits(item) if persian else item for item in titles)
            found.append(Alert(datetime.datetime.combine(today, MORNING), "events", title, message))
        holiday = _tomorrow_holiday(year, today, persian)
        if holiday:
            title = "فردا تعطیل است" if persian else "Tomorrow is a holiday"
            found.append(Alert(datetime.datetime.combine(today, EVENING), "holiday", title, holiday))
    coming = astro.coming_nowruz(today)
    if coming is not None and coming[1] <= 1:
        moment = astro.to_minute(astro.tahvil(coming[0]))
        if moment.date() == today:
            title = "سال نو مبارک!" if persian else "Sal-e no mobarak!"
            message = i18n.digits(f"تحویل سال {coming[0]}") if persian else f"Tahvil-e Sal {coming[0]}"
            found.append(Alert(moment, "tahvil", title, message))
    return sorted(found, key=lambda alert: alert.moment)


def today_alerts(now: datetime.datetime) -> list[Alert]:
    """The notifications of today, from the settings, your events and what the cache has."""
    today = now.date()
    try:
        city = prayer.default_city()
    except LookupError:
        city = prayer.find_city(prayer.DEFAULT_CITY)
    number = jalali.from_gregorian(today)[0]
    saved = data.saved_year(number, today)
    year = saved[1] if saved else None
    times: prayer.PrayerTimes | None = None
    if city.key == prayer.DEFAULT_CITY:
        times = data.official_times(cache.load("prayer-tehran", today), today)
    reminders = events.load()[0] if events.events_file().exists() else []
    return alerts(
        today,
        city,
        year,
        times or prayer.compute(city, today),
        reminders,
        persian=config.get("language") == "fa",
        before=int(config.get("notify_before")),
        azan=config.is_on("notify_azan"),
        day_events=config.is_on("notify_events"),
    )


def due(found: Sequence[Alert], now: datetime.datetime, sent: set[str]) -> list[Alert]:
    """The notifications to show now."""
    return [alert for alert in found if alert.moment <= now < alert.moment + GRACE and alert.key not in sent]


def sent_today(today: datetime.date) -> set[str]:
    found = cache.load(SENT, today)
    keys = found.get("keys", []) if found else []
    return {str(key) for key in keys}


def remember_sent(today: datetime.date, keys: set[str]) -> None:
    cache.save(SENT, {"keys": sorted(keys)}, today)


# One watcher at a time


def _pid_file() -> Path:
    return Path(locations.cache_folder()) / PID_FILE


def alive(pid: int) -> bool:
    """Whether a process runs."""
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        code = ctypes.c_ulong()
        ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        kernel32.CloseHandle(handle)
        return bool(ok) and code.value == 259  # STILL_ACTIVE
    else:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True


def running() -> int | None:
    """The process ID of the watcher, when one runs."""
    try:
        pid = int(_pid_file().read_text(encoding="ascii").strip())
    except (OSError, ValueError):
        return None
    return pid if alive(pid) else None


def _claim() -> bool:
    other = running()
    if other is not None and other != os.getpid():
        return False
    path = _pid_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(os.getpid()), encoding="ascii")
    except OSError:
        return False
    return True


def _release() -> None:
    try:
        if int(_pid_file().read_text(encoding="ascii").strip()) == os.getpid():
            _pid_file().unlink()
    except (OSError, ValueError):
        pass


def watch(
    clock: Callable[[], datetime.datetime] = datetime.datetime.now,
    sleep: Callable[[float], object] = time.sleep,
    send: Callable[[str, str, int], None] = notify.notify,
    rounds: int | None = None,
) -> bool:
    """Shows the notifications at their time until stopped; False when another watcher runs.

    ``rounds`` stops after that many checks (for tests).
    """
    if not _claim():
        return False
    try:
        count = 0
        while rounds is None or count < rounds:
            count += 1
            now = clock()
            config.forget()  # the settings may have changed
            try:
                found = today_alerts(now)
            except Exception:  # a broken file: try again in a minute
                found = []
            sent = sent_today(now.date())
            for alert in due(found, now, sent):
                with contextlib.suppress(notify.NotificationError):
                    send(alert.title, alert.message, notify.display_time_ms(alert.message))
                sent.add(alert.key)
                remember_sent(now.date(), sent)
            midnight = datetime.datetime.combine(now.date() + datetime.timedelta(days=1), datetime.time(0, 0, 30))
            following = min([alert.moment for alert in found if alert.moment > now] + [midnight])
            sleep(max(1.0, min(60.0, (following - now).total_seconds())))
    finally:
        _release()
    return True


# Starting the watcher at every login


def launcher() -> list[str]:
    """The command that runs the watcher, without a window on Windows."""
    if getattr(sys, "frozen", False):
        windowed = Path(sys.executable).with_name("tirw.exe")
        return [str(windowed if windowed.exists() else Path(sys.executable)), "notify", "watch"]
    command = os.environ.get("TIR_COMMAND")  # the launcher of the install script
    if command:
        return [command, "notify", "watch"]
    from .shells import this_program

    program = this_program()
    if os.name == "nt":
        windowless = Path(program[0]).with_name("pythonw.exe")
        if windowless.exists():
            program = [str(windowless), *program[1:]]
    return [*program, "notify", "watch"]


def agent_file() -> Path:
    """Where the login item lives on macOS and Linux."""
    if sys.platform == "darwin":
        return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        return base / "autostart" / "tir-notify.desktop"


def _desktop_quote(argument: str) -> str:
    """An argument of the Exec line of a desktop entry."""
    if argument and not any(character in argument for character in " \t\n\"'\\><~|&;$*?#()`"):
        return argument.replace("%", "%%")
    escaped = "".join("\\" + character if character in '"`$\\' else character for character in argument)
    return '"' + escaped.replace("%", "%%") + '"'


def desktop_entry(command: Sequence[str]) -> str:
    return "\n".join(
        [
            "[Desktop Entry]",
            "Type=Application",
            "Name=tir notifications",
            "Comment=Azan, your events and holidays at their time (tir notify)",
            "Exec=" + " ".join(_desktop_quote(part) for part in command),
            "Terminal=false",
            "NoDisplay=true",
            "X-GNOME-Autostart-enabled=true",
            "",
        ]
    )


ENVIRONMENT = ("HOME", "TIR_CONFIG_DIR", "TIR_CACHE_DIR", "TIR_CITY", "TIR_PERSIAN", "XDG_CONFIG_HOME")


def launch_agent(command: Sequence[str]) -> bytes:
    """The launch agent of macOS; the watcher sees the folders of the shell that set it up."""
    import plistlib

    agent = {
        "Label": LABEL,
        "ProgramArguments": list(command),
        "EnvironmentVariables": {name: os.environ[name] for name in ENVIRONMENT if os.environ.get(name)},
        "RunAtLoad": True,
        "KeepAlive": {"SuccessfulExit": False},
        "ProcessType": "Background",
    }
    return plistlib.dumps(agent)


def _run(command: Sequence[str]) -> bool:
    try:
        return subprocess.run(list(command), capture_output=True, timeout=30, check=False).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def start(command: Sequence[str]) -> None:
    """Starts the watcher now, apart from the terminal."""
    options: dict[str, object] = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if os.name == "nt":
        options["creationflags"] = (
            getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            | getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
    else:
        options["start_new_session"] = True
    subprocess.Popen(list(command), **options)  # type: ignore[call-overload]


def stop() -> bool:
    """Stops the running watcher; False when none runs."""
    pid = running()
    if pid is None:
        return False
    if sys.platform == "win32":
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel32.OpenProcess(0x0001, False, pid)  # PROCESS_TERMINATE
        if handle:
            kernel32.TerminateProcess(handle, 0)
            kernel32.CloseHandle(handle)
    else:
        import signal

        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            return False
    with contextlib.suppress(OSError):
        _pid_file().unlink()
    return True


def installed() -> str:
    """Where the watcher starts at login, or ""."""
    if sys.platform == "win32":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                winreg.QueryValueEx(key, RUN_VALUE)
        except OSError:
            return ""
        return "HKCU\\" + RUN_KEY + " (" + RUN_VALUE + ")"
    else:
        path = agent_file()
        return str(path) if path.exists() else ""


def install(command: Sequence[str] | None = None, start_now: bool = True) -> str:
    """Starts the watcher at every login (and now); returns where."""
    command = list(command or launcher())
    if sys.platform == "win32":
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.SetValueEx(key, RUN_VALUE, 0, winreg.REG_SZ, subprocess.list2cmdline(command))
        where = "HKCU\\" + RUN_KEY + " (" + RUN_VALUE + ")"
    else:
        path = agent_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        if sys.platform == "darwin":
            path.write_bytes(launch_agent(command))
        else:
            path.write_text(desktop_entry(command), encoding="utf-8")
        where = str(path)
    if start_now:
        stop()
        if sys.platform == "darwin":
            _run(["launchctl", "unload", str(agent_file())])
            loaded = _run(["launchctl", "load", "-w", str(agent_file())])
            for _ in range(10 if loaded else 0):  # launchd starts it in a moment
                if running() is not None:
                    break
                time.sleep(0.5)
            if running() is None:  # no session of launchd here: start it all the same
                start(command)
        else:
            start(command)
    return where


def uninstall() -> bool:
    """Stops the watcher and no longer starts it at login; False when it was not set up."""
    found = bool(installed())
    if sys.platform == "win32":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, RUN_VALUE)
        except OSError:
            pass
    else:
        path = agent_file()
        if sys.platform == "darwin" and path.exists():
            _run(["launchctl", "unload", "-w", str(path)])
        with contextlib.suppress(FileNotFoundError):
            path.unlink()
    stopped = stop()
    return found or stopped


def describe(alert: Alert, persian: bool = False) -> str:
    clock = f"{alert.moment:%H:%M}"
    message = alert.message.replace("\n", " / ")
    return f"{i18n.digits(clock) if persian else clock}  {alert.title}: {message}"


def status_json(now: datetime.datetime) -> str:
    """The state of the notifications, for scripts."""
    return json.dumps(
        {
            "installed": installed(),
            "running": running(),
            "next": [
                {"time": alert.moment.isoformat(timespec="minutes"), "title": alert.title, "message": alert.message}
                for alert in today_alerts(now)
                if alert.moment > now
            ],
        },
        ensure_ascii=False,
        indent=2,
    )
