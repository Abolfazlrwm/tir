"""The entry point of the standalone executable that PyInstaller builds for each release.

pyinstaller --onedir --name tir --paths . scripts/pyinstaller_entry.py
"""

from tir.__main__ import main

raise SystemExit(main())
