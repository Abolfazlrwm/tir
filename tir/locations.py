"""Where tir keeps its files.

Only ``os`` and ``sys`` are used here, so that the quick greeting of a new terminal can find
its files without loading anything else.
"""

from __future__ import annotations

import os
import sys


def _home() -> str:
    return os.path.expanduser("~")


def _is_macos() -> bool:
    return sys.platform == "darwin"


def cache_folder() -> str:
    """The folder of the cache; the ``TIR_CACHE_DIR`` environment variable overrides it."""
    override = os.environ.get("TIR_CACHE_DIR")
    if override:
        return override
    if os.name == "nt":
        return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.join(_home(), "AppData", "Local"), "tir")
    if _is_macos():
        return os.path.join(_home(), "Library", "Caches", "tir")
    return os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.join(_home(), ".cache"), "tir")


def config_folder() -> str:
    """The folder of the settings and the events; ``TIR_CONFIG_DIR`` overrides it."""
    override = os.environ.get("TIR_CONFIG_DIR")
    if override:
        return override
    if os.name == "nt":
        return os.path.join(os.environ.get("APPDATA") or os.path.join(_home(), "AppData", "Roaming"), "tir")
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(_home(), ".config"), "tir")
