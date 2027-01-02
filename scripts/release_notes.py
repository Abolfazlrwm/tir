"""Prints the notes of a version from CHANGELOG.md, for the GitHub release.

python scripts/release_notes.py 27.01.02
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

CHANGELOG = Path(__file__).resolve().parent.parent / "CHANGELOG.md"
SITE = "https://abolfazlrwm.github.io/tir"


def notes(version: str) -> str:
    text = CHANGELOG.read_text(encoding="utf-8")
    pattern = rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|^\[[^\]]+\]: |\Z)"
    match = re.search(pattern, text, re.S | re.M)
    if not match:
        raise SystemExit(f"version {version} is not in {CHANGELOG.name}")
    install = f"""

### Install

Linux and macOS, with Python 3.10 or later:

```sh
curl -fsSL {SITE}/install.sh | sh
```

Windows, in PowerShell (no Python needed):

```powershell
irm {SITE}/install.ps1 | iex
```

Both install tir for your user and run `tir setup`, which shows the date in every new terminal
(`tir setup --remove` undoes it). With [Scoop](https://scoop.sh) on Windows:
`scoop bucket add tir https://github.com/Abolfazlrwm/tir`, then `scoop install tir` and `tir setup`.
With [Homebrew](https://brew.sh): `brew tap abolfazlrwm/tir https://github.com/Abolfazlrwm/tir`, then
`brew install abolfazlrwm/tir/tir`.
An installed tir updates itself with `tir update`. With Python on any system:

```sh
pipx install git+https://github.com/Abolfazlrwm/tir@v{version}
tir setup
```

The files below: `tir.pyz` is tir in one file for Python 3.10 or later, `tir-windows-x64.zip`
is the Windows program that the install script uses (it starts quickly), `tir-windows-x64.exe`
is the same program as one portable file, and the wheel is for `pip install`."""
    return match.group(1).strip() + install


if __name__ == "__main__":
    print(notes(sys.argv[1]))
