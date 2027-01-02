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


CHECK_EVERY_DAYS = 7


def check_due(today: datetime.date) -> bool:
    """Whether the last look for a new version is a week old, or there was none."""
    found = cache.load_saved("update")
    return found is None or (today - found[0]).days >= CHECK_EVERY_DAYS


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


PYPI_NAME = "tir-calendar"  # "tir" is taken on PyPI
WINGET_ID = "Abolfazlrwm.tir"
HOMEBREW_FORMULA = "abolfazlrwm/tir/tir"


def distribution() -> str:
    """The name of the installed package: "tir-calendar" when it came from PyPI, else "tir"."""
    from importlib import metadata

    try:
        metadata.distribution(PYPI_NAME)
    except metadata.PackageNotFoundError:
        return "tir"
    return PYPI_NAME


def method() -> str:
    """How tir was installed: "scoop", "winget", "windows", "homebrew", "archive", "system", "pipx" or "pip"."""
    if getattr(sys, "frozen", False):
        folders = [folder.lower() for folder in Path(sys.executable).parts]
        if "scoop" in folders and "apps" in folders:
            return "scoop"
        if "winget" in folders and "packages" in folders:
            return "winget"
        return "windows"
    found = archive()
    if found is not None:
        return "homebrew" if "Cellar" in found.parts else "archive"
    if "pipx" in Path(sys.prefix).parts:
        return "pipx"
    module = Path(__file__).as_posix()
    if module.startswith("/usr/") and not module.startswith("/usr/local/"):  # e.g. the AUR package
        return "system"
    return "pip"


def command(version: str) -> list[str]:
    """The command that installs a version, for the way tir was installed."""
    kind = method()
    if kind == "scoop":
        return ["scoop", "update", "tir"]
    if kind == "winget":
        return ["winget", "upgrade", "--id", WINGET_ID]
    if kind == "windows":
        return ["powershell", "-NoProfile", "-Command", WINDOWS_INSTALL]
    if kind == "homebrew":
        return ["brew", "upgrade", HOMEBREW_FORMULA]
    if kind == "pipx":
        if distribution() == PYPI_NAME:
            return ["pipx", "upgrade", PYPI_NAME]
        return ["pipx", "install", "--force", wheel(version)]
    if distribution() == PYPI_NAME:
        return [sys.executable, "-m", "pip", "install", "--upgrade", PYPI_NAME]
    return [sys.executable, "-m", "pip", "install", "--upgrade", wheel(version)]


def install(version: str) -> str:
    """Installs a version; returns what was done."""
    import subprocess
    import urllib.error
    import urllib.request

    kind = method()
    if kind in ("scoop", "winget"):
        how = subprocess.list2cmdline(command(version))
        raise UpdateError(f"a running program cannot replace itself; run: {how}")
    if kind == "windows":
        raise UpdateError(f"a running program cannot replace itself; in PowerShell, run: {WINDOWS_INSTALL}")
    if kind == "system":
        raise UpdateError("tir came with a package of your system; update it there, e.g. yay -Syu tir")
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
    try:
        result = subprocess.run(command(version), check=False)
    except OSError as error:
        raise UpdateError(f"{command(version)[0]} could not be started ({error})") from error
    if result.returncode != 0:
        raise UpdateError("the installation failed; see above")
    return f"Installed tir {version}"
