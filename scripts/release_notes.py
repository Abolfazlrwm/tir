"""Prints the notes of a version from CHANGELOG.md, for the GitHub release.

python scripts/release_notes.py 26.12.31
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

CHANGELOG = Path(__file__).resolve().parent.parent / "CHANGELOG.md"


def notes(version: str) -> str:
    text = CHANGELOG.read_text(encoding="utf-8")
    pattern = rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|^\[[^\]]+\]: |\Z)"
    match = re.search(pattern, text, re.S | re.M)
    if not match:
        raise SystemExit(f"version {version} is not in {CHANGELOG.name}")
    install = (
        "\n\n### Install\n\n"
        "```sh\n"
        f"pipx install git+https://github.com/Abolfazlrwm/tir@v{version}\n"
        "```\n"
        "or download the wheel below and run `pip install tir-*.whl`. On Windows without Python,\n"
        "download `tir-*-windows-x64.exe`, rename it to `tir.exe` and run it in a terminal."
    )
    return match.group(1).strip() + install


if __name__ == "__main__":
    print(notes(sys.argv[1]))
