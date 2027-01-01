"""The entry point of the standalone executable that PyInstaller builds for each release.

pyinstaller --onefile --name tir --paths . scripts/pyinstaller_entry.py
"""

from tir.cli import main

raise SystemExit(main())
