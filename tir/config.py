"""The settings of tir: a small file of "key = value" lines.

``tir config`` shows and changes them. The file lives in the folder of the user's settings
(``%APPDATA%\\tir`` on Windows, ``~/.config/tir`` elsewhere); the ``TIR_CONFIG_DIR``
environment variable overrides the folder.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import locations

_TRUE = ("on", "yes", "true", "1")
_FALSE = ("off", "no", "false", "0")


@dataclass(frozen=True)
class Setting:
    key: str
    default: str
    help: str
    choices: tuple[str, ...] = ()


SETTINGS: tuple[Setting, ...] = (
    Setting("city", "tehran", "city of the prayer times (the TIR_CITY environment variable overrides it)"),
    Setting("style", "modern", "look of the calendar", ("modern", "classic", "compact")),
    Setting("notifications", "on", "desktop notifications of tir: the quote and coming holidays", ("on", "off")),
    Setting("greeting", "full", "what tir greet shows: two lines (full) or one (short)", ("full", "short")),
    Setting("greeting_once", "off", "greet in the first terminal of the day only", ("on", "off")),
    Setting("reminders", "7", "how many days ahead the greeting shows your events (0-60)"),
    Setting(
        "theme", "default", "colors of tir (tir themes shows them)", ("default", "nord", "dracula", "gruvbox", "mono")
    ),
    Setting(
        "persian",
        "auto",
        "Persian text: visual for terminals that cannot write right to left, logical for those that can",
        ("auto", "visual", "logical"),
    ),
    Setting("update_check", "on", "look for a new version of tir once a week", ("on", "off")),
)
_BY_KEY = {setting.key: setting for setting in SETTINGS}
_loaded: dict[str, str] | None = None


def config_dir() -> Path:
    """The folder of the settings and the events."""
    return Path(locations.config_folder())


def config_file() -> Path:
    return config_dir() / "config.ini"


def setting(key: str) -> Setting:
    try:
        return _BY_KEY[key.strip().lower()]
    except KeyError:
        raise KeyError(f"unknown setting {key!r}; the settings are: {', '.join(_BY_KEY)}") from None


def _parse(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(("#", ";", "[")):
            continue
        key, separator, value = line.partition("=")
        if separator:
            values[key.strip().lower()] = value.strip()
    return values


def load() -> dict[str, str]:
    """The settings of the file (read once); a missing or unreadable file has none."""
    global _loaded
    if _loaded is None:
        try:
            _loaded = _parse(config_file().read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError):
            _loaded = {}
    return _loaded


def forget() -> None:
    """Reads the file again next time (after it changed)."""
    global _loaded
    _loaded = None


def get(key: str) -> str:
    """The value of a setting: from the file when it is valid there, else the default."""
    item = setting(key)
    value = load().get(item.key)
    if value is not None:
        try:
            return normalize(item.key, value)
        except ValueError:
            pass
    return item.default


def is_on(key: str) -> bool:
    return get(key) == "on"


def normalize(key: str, value: str) -> str:
    """Checks a value and writes it the way tir keeps it; raises ValueError when it is wrong."""
    item = setting(key)
    cleaned = value.strip()
    lowered = cleaned.lower()
    if item.choices == ("on", "off"):
        if lowered in _TRUE:
            return "on"
        if lowered in _FALSE:
            return "off"
        raise ValueError(f"{key} must be on or off")
    if item.choices:
        if lowered not in item.choices:
            raise ValueError(f"{key} must be one of: {', '.join(item.choices)}")
        return lowered
    if item.key == "reminders":
        try:
            days = int(lowered.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")))
        except ValueError:
            raise ValueError("reminders must be a number of days") from None
        if not 0 <= days <= 60:
            raise ValueError("reminders must be between 0 and 60 days")
        return str(days)
    if item.key == "city":
        from . import prayer

        try:
            return prayer.find_city(cleaned).key
        except LookupError as error:
            raise ValueError(str(error.args[0])) from None
    return cleaned


def save(key: str, value: str | None) -> Path:
    """Sets a value (None removes it), keeping the other lines and comments of the file."""
    item = setting(key)
    if value is not None:
        value = normalize(item.key, value)
    path = config_file()
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        lines = ["# Settings of tir: change them with `tir config KEY VALUE`."]
    kept = []
    replaced = False
    for line in lines:
        name, separator, _ = line.strip().partition("=")
        if separator and name.strip().lower() == item.key:
            if value is not None and not replaced:
                kept.append(f"{item.key} = {value}")
                replaced = True
            continue
        kept.append(line)
    if value is not None and not replaced:
        kept.append(f"{item.key} = {value}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(kept) + "\n", encoding="utf-8")
    forget()
    return path
