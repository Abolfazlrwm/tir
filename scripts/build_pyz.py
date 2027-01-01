"""Builds tir.pyz: tir as a single file that runs with Python 3.10 or later (a zip application).

python scripts/build_pyz.py dist/tir.pyz

The install script for Linux and macOS (site/install.sh) downloads this file from the latest
release.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
import zipapp
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# zipapp's own __main__.py would drop the exit status of tir.
MAIN = "import sys\n\nfrom tir.__main__ import main\n\nsys.exit(main())\n"


def build(target: Path) -> Path:
    with tempfile.TemporaryDirectory() as folder:
        staging = Path(folder)
        shutil.copytree(ROOT / "tir", staging / "tir", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (staging / "__main__.py").write_text(MAIN, encoding="utf-8")
        target.parent.mkdir(parents=True, exist_ok=True)
        zipapp.create_archive(staging, target, interpreter="/usr/bin/env python3", compressed=True)
    return target


if __name__ == "__main__":
    print(build(Path(sys.argv[1] if len(sys.argv) > 1 else "dist/tir.pyz")))
