# PyInstaller: tir.exe (for terminals) and tirw.exe (without a window, for the notifications of
# "tir notify"), sharing one folder. Build with: pyinstaller --distpath onedir scripts/tir.spec
# ruff: noqa

import os

root = os.path.dirname(SPECPATH)
analysis = Analysis([os.path.join(SPECPATH, "pyinstaller_entry.py")], pathex=[root])
archive = PYZ(analysis.pure)
console = EXE(archive, analysis.scripts, [], exclude_binaries=True, name="tir", console=True)
windowless = EXE(archive, analysis.scripts, [], exclude_binaries=True, name="tirw", console=False)
COLLECT(console, windowless, analysis.binaries, analysis.datas, name="tir")
