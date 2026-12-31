"""Keeps the data of time.ir for the day, so each page is downloaded at most once a day."""

from __future__ import annotations

import datetime
import json
import os
import sys
from pathlib import Path
from typing import Any

CACHE_FORMAT = 3


def cache_dir() -> Path:
    """The folder of the cache; the ``TIR_CACHE_DIR`` environment variable overrides it."""
    override = os.environ.get("TIR_CACHE_DIR")
    if override:
        return Path(override)
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "tir"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "tir"
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "tir"


def cache_file(name: str) -> Path:
    return cache_dir() / (name + ".json")


def load(name: str, today: datetime.date) -> dict[str, Any] | None:
    """Returns the data saved today under ``name``, or None."""
    try:
        data = json.loads(cache_file(name).read_text(encoding="utf-8"))
        if data.get("format") != CACHE_FORMAT or data.get("date") != today.isoformat():
            return None
        value = data["data"]
        return value if isinstance(value, dict) else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def save(name: str, value: dict[str, Any], today: datetime.date) -> None:
    """Saves the data; failing to write the cache never stops the program."""
    payload = {"format": CACHE_FORMAT, "date": today.isoformat(), "data": value}
    target = cache_file(name)
    temporary = target.with_name(target.name + ".tmp")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        os.replace(str(temporary), str(target))
    except OSError:
        pass


def clear() -> None:
    """Removes every file of the cache."""
    try:
        for path in cache_dir().glob("*.json"):
            path.unlink()
    except OSError:
        pass
