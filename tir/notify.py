"""Desktop notifications on Linux and BSD (notify-send), macOS and Windows."""

from __future__ import annotations

import base64
import shutil
import subprocess
import sys
from collections.abc import Sequence
from xml.sax.saxutils import escape

from .model import CalendarDay, Snapshot

# The application ID of Windows PowerShell, which can show toast notifications.
_POWERSHELL_APP_ID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"
# PowerShell also treats these characters as single quotes, so none may reach its strings.
_XML_ENTITIES = {
    "'": "&apos;",
    '"': "&quot;",
    "\u2018": "&#8216;",
    "\u2019": "&#8217;",
    "\u201a": "&#8218;",
    "\u201b": "&#8219;",
}


class NotificationError(Exception):
    """No notification could be shown."""


def display_time_ms(text: str) -> int:
    """How long a notification stays on screen: enough time to read it."""
    return max(5000, min(20000, 2000 + 300 * len(text.split())))


def notify(title: str, message: str, timeout_ms: int = 5000) -> None:
    if sys.platform == "win32":
        _notify_windows(title, message, long_duration=timeout_ms > 7000)
    elif sys.platform == "darwin":
        _notify_macos(title, message)
    else:
        _notify_freedesktop(title, message, timeout_ms)


def _run(command: list[str]) -> None:
    try:
        subprocess.run(
            command,
            check=True,
            timeout=15,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError as error:
        raise NotificationError(f"{command[0]!r} was not found on this system") from error
    except (OSError, subprocess.SubprocessError) as error:
        raise NotificationError(f"{command[0]!r} failed ({error})") from error


def _notify_freedesktop(title: str, message: str, timeout_ms: int) -> None:
    _run(["notify-send", "-t", str(timeout_ms), "--", title, message])


def _applescript_string(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _notify_macos(title: str, message: str) -> None:
    script = f"display notification {_applescript_string(message)} with title {_applescript_string(title)}"
    _run(["osascript", "-e", script])


def windows_toast_script(title: str, message: str, long_duration: bool = False) -> str:
    """The PowerShell script that shows a toast notification on Windows 10 and 11."""
    toast = (
        '<toast duration="{}"><visual><binding template="ToastGeneric">'
        "<text>{}</text><text>{}</text>"
        "</binding></visual></toast>"
    ).format(
        "long" if long_duration else "short",
        escape(title, _XML_ENTITIES),
        escape(message, _XML_ENTITIES),
    )
    manager = "Windows.UI.Notifications.ToastNotificationManager"
    document = "Windows.Data.Xml.Dom.XmlDocument"
    runtime = "ContentType = WindowsRuntime"
    return "\n".join(
        [
            "$ErrorActionPreference = 'Stop'",
            "$ProgressPreference = 'SilentlyContinue'",
            f"[{manager}, Windows.UI.Notifications, {runtime}] > $null",
            f"[{document}, {document}, {runtime}] > $null",
            f"$document = New-Object {document}",
            f"$document.LoadXml('{toast}')",
            "$toast = New-Object Windows.UI.Notifications.ToastNotification $document",
            f"[{manager}]::CreateToastNotifier('{_POWERSHELL_APP_ID}').Show($toast)",
        ]
    )


def windows_toast_command(title: str, message: str, long_duration: bool = False) -> list[str]:
    script = windows_toast_script(title, message, long_duration)
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded]


def _notify_windows(title: str, message: str, long_duration: bool) -> None:
    command = windows_toast_command(title, message, long_duration)
    if shutil.which(command[0]) is None:
        raise NotificationError("'powershell.exe' was not found on this system")
    try:
        # PowerShell needs a moment to start; the terminal does not wait for it.
        subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError as error:
        raise NotificationError(f"'powershell.exe' could not be started ({error})") from error


# What to notify


def quote_notification(snapshot: Snapshot) -> tuple[str, str] | None:
    """Returns (title, message) for the quote of the day, or None."""
    quote = snapshot.quote
    if quote is None:
        return None
    title = f"time.ir - {quote.author}" if quote.author else "time.ir"
    return title, quote.text


def _next_days(days: Sequence[CalendarDay], count: int = 2) -> list[CalendarDay | None]:
    for index, day in enumerate(days):
        if day.is_today:
            following = list(days[index + 1 : index + 1 + count])
            return following + [None] * (count - len(following))
    return [None] * count


def _holiday_titles(snapshot: Snapshot, day: CalendarDay) -> list[str]:
    if not day.in_month:
        return []
    return [
        event.title
        for event in snapshot.calendar.events
        if event.is_holiday and (event.month, event.day) == (snapshot.solar.month, day.solar)
    ]


def holiday_notification(snapshot: Snapshot) -> tuple[str, str] | None:
    """Returns (title, message) when tomorrow or the day after is a day off, or None."""
    tomorrow, day_after = _next_days(snapshot.calendar.days)
    tomorrow_off = bool(tomorrow and tomorrow.is_day_off)
    day_after_off = bool(day_after and day_after.is_day_off)
    if tomorrow_off and day_after_off:
        text = "فردا و پس فردا تعطیل هستند"
    elif tomorrow_off:
        text = "فردا تعطیل است"
    elif day_after_off:
        text = "پس فردا تعطیل است"
    else:
        return None
    titles = []
    for day, is_off in ((tomorrow, tomorrow_off), (day_after, day_after_off)):
        if is_off and day is not None:
            titles += _holiday_titles(snapshot, day)
    if titles:
        text += "\n" + "\n".join(titles)
    return "time.ir", text
