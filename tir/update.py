"""``tir update``: a newer version of tir, and getting it.

The latest release is looked up on GitHub once a week, with the download of the calendar of
time.ir in the background (``tir config update_check off`` stops it); the greeting then says when
a new version is out. ``tir update`` installs it in the way tir was installed.
"""

from __future__ import annotations

import datetime
import os
import sys
from pathlib import Path

from . import __url__, __version__, cache

LATEST = "https://api.github.com/repos/Abolfazlrwm/tir/releases/latest"
DOWNLOADS = "https://github.com/Abolfazlrwm/tir/releases/download"
WINDOWS_INSTALL = "irm https://abolfazlrwm.github.io/tir/install.ps1 | iex"


class UpdateError(Exception):
    """The latest version could not be found or installed."""


def parts(version: str) -> tuple[int, ...]:
    try:
        return tuple(int(part) for part in version.strip().lstrip("v").split("."))
    except ValueError:
        return ()


def is_newer(candidate: str, current: str = __version__) -> bool:
    return parts(candidate) > parts(current)


def latest(timeout: float = 10) -> str:
    """The version of the latest release on GitHub."""
    import json
    import urllib.error
    import urllib.request

    request = urllib.request.Request(
        LATEST, headers={"User-Agent": f"tir/{__version__} (+{__url__})", "Accept": "application/vnd.github+json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            tag = json.loads(response.read().decode("utf-8"))["tag_name"]
    except (urllib.error.URLError, OSError, ValueError, KeyError, TypeError) as error:
        raise UpdateError(f"GitHub is not reachable ({error})") from error
    return str(tag).lstrip("v")


def remember(version: str, today: datetime.date) -> None:
    cache.save("update", {"latest": version}, today)


def remembered() -> str:
    """The latest version found by the last check, or ""."""
    found = cache.load_saved("update")
    return str(found[1].get("latest", "")) if found else ""


def wheel(version: str) -> str:
    """The address of the wheel of a version (its file name has the version written by pip)."""
    normalized = ".".join(str(int(part)) for part in version.split("."))
    return f"{DOWNLOADS}/v{version}/tir-{normalized}-py3-none-any.whl"


def archive() -> Path | None:
    """The zip application (tir.pyz) that runs, if tir runs as one."""
    main = sys.modules.get("__main__")
    path = Path(getattr(main, "__file__", "") or "").parent
    return path if path.suffix.lower() == ".pyz" else None


def method() -> str:
    """How tir was installed: "scoop", "windows", "archive", "pipx" or "pip"."""
    if getattr(sys, "frozen", False):
        folders = [folder.lower() for folder in Path(sys.executable).parts]
        return "scoop" if "scoop" in folders and "apps" in folders else "windows"
    if archive() is not None:
        return "archive"
    if "pipx" in Path(sys.prefix).parts:
        return "pipx"
    return "pip"


def command(version: str) -> list[str]:
    """The command that installs a version, for the way tir was installed."""
    kind = method()
    if kind == "scoop":
        return ["scoop", "update", "tir"]
    if kind == "windows":
        return ["powershell", "-NoProfile", "-Command", WINDOWS_INSTALL]
    if kind == "pipx":
        return ["pipx", "install", "--force", wheel(version)]
    return [sys.executable, "-m", "pip", "install", "--upgrade", wheel(version)]


def install(version: str) -> str:
    """Installs a version; returns what was done."""
    import subprocess
    import urllib.error
    import urllib.request

    kind = method()
    if kind == "scoop":
        raise UpdateError("a running program cannot replace itself; run: scoop update tir")
    if kind == "windows":
        raise UpdateError(f"a running program cannot replace itself; in PowerShell, run: {WINDOWS_INSTALL}")
    if kind == "archive":
        target = archive()
        assert target is not None
        download = target.with_name(target.name + ".download")
        try:
            urllib.request.urlretrieve(f"{DOWNLOADS}/v{version}/tir.pyz", download)
            subprocess.run([sys.executable, str(download), "--version"], check=True, capture_output=True, timeout=60)
            os.replace(download, target)
        except (urllib.error.URLError, OSError, subprocess.SubprocessError) as error:
            raise UpdateError(f"could not download tir {version} ({error})") from error
        return f"Installed tir {version} in {target}"
    result = subprocess.run(command(version), check=False)
    if result.returncode != 0:
        raise UpdateError("the installation failed; see above")
    return f"Installed tir {version}"
