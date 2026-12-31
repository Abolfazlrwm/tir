"""Keeps today's data from time.ir, so the site is visited at most once a day."""

from __future__ import annotations

import datetime
import json
import os
import sys
from pathlib import Path
from typing import Optional

from .model import Snapshot

CACHE_FORMAT = 2
FILE_NAME = "today.json"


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


def cache_file() -> Path:
    return cache_dir() / FILE_NAME


def load(today: datetime.date) -> Optional[Snapshot]:
    """Returns the data saved today, or None when there is none or it is unreadable."""
    try:
        data = json.loads(cache_file().read_text(encoding="utf-8"))
        if data.get("format") != CACHE_FORMAT or data.get("date") != today.isoformat():
            return None
        return Snapshot.from_dict(data["snapshot"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def save(snapshot: Snapshot, today: datetime.date) -> None:
    """Saves the data; failing to write the cache never stops the program."""
    payload = {"format": CACHE_FORMAT, "date": today.isoformat(), "snapshot": snapshot.to_dict()}
    target = cache_file()
    temporary = target.with_name(target.name + ".tmp")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        os.replace(str(temporary), str(target))
    except OSError:
        pass


def clear() -> None:
    try:
        cache_file().unlink()
    except OSError:
        pass
