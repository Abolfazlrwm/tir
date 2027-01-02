"""The entry point of the standalone executables that PyInstaller builds for each release.

pyinstaller --distpath onedir scripts/tir.spec      tir.exe and tirw.exe in one folder
pyinstaller --onefile --name tir --paths . scripts/pyinstaller_entry.py
"""

import os
import sys

if sys.stdout is None:  # tirw.exe, without a console: tir notify watch in the background
    sys.stdout = sys.stderr = open(os.devnull, "w")  # noqa: SIM115

from tir.__main__ import main

raise SystemExit(main())
