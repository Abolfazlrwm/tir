"""Writes the manifest of tir in the Scoop bucket of this repository.

    python scripts/scoop.py VERSION SHA256

The release workflow runs it once the Windows build of a release is published; Scoop users then
get the new version with "scoop update tir".
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

MANIFEST = Path(__file__).resolve().parent.parent / "bucket" / "tir.json"
REPOSITORY = "https://github.com/Abolfazlrwm/tir"
DOWNLOAD = REPOSITORY + "/releases/download/v{version}/tir-windows-x64.zip"


def manifest(version: str, sha256: str) -> dict[str, object]:
    return {
        "version": version,
        "description": "Iran's calendar in your terminal: Jalali, Gregorian and Hijri dates, holidays, prayer times",
        "homepage": "https://abolfazlrwm.github.io/tir/",
        "license": "BSD-3-Clause",
        "notes": "Be greeted in every new terminal: tir setup",
        "architecture": {"64bit": {"url": DOWNLOAD.format(version=version), "hash": sha256}},
        "bin": "tir.exe",
        "checkver": {"github": REPOSITORY},
        "autoupdate": {"architecture": {"64bit": {"url": DOWNLOAD.format(version="$version")}}},
    }


def main() -> None:
    if len(sys.argv) != 3 or len(sys.argv[2]) != 64:
        raise SystemExit("usage: python scripts/scoop.py VERSION SHA256")
    version, sha256 = sys.argv[1].lstrip("v"), sys.argv[2].lower()
    MANIFEST.parent.mkdir(exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest(version, sha256), indent=4) + "\n", encoding="utf-8", newline="\n")
    print(f"{MANIFEST.name}: tir {version}")


if __name__ == "__main__":
    main()
