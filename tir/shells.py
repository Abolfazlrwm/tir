"""``tir setup``: the greeting of tir in every new terminal.

tir adds a few marked lines to the startup file of each shell, and ``tir setup --remove``
takes exactly those lines out again:

* PowerShell: the profile of Windows PowerShell and of PowerShell 7 (``$PROFILE``)
* bash: ``~/.bashrc``, or ``~/.bash_profile`` on macOS, where terminals start login shells
* zsh: ``~/.zshrc`` (in ``$ZDOTDIR`` when it is set)
* fish: a file of its own, ``~/.config/fish/conf.d/tir.fish``

The lines run ``tir greet`` only in interactive shells whose output is a terminal, so scripts,
``scp`` and ``rsync`` are not affected. Files keep their encoding and line endings.
"""

from __future__ import annotations

import codecs
import os
import shlex
import shutil
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

BEGIN = "# >>> tir >>>"
END = "# <<< tir <<<"
SHELLS = ("powershell", "pwsh", "bash", "zsh", "fish")
NAMES = {
    "powershell": "Windows PowerShell",
    "pwsh": "PowerShell 7",
    "bash": "bash",
    "zsh": "zsh",
    "fish": "fish",
}
ABOUT = "# tir shows the date when a terminal opens: https://github.com/Abolfazlrwm/tir"
UNDO = '# Remove these lines with "tir setup --remove".'
# PowerShell arguments of a session that runs a command or a script and exits.
_POWERSHELL_BATCH = r"'^[-/](c|com|command|f|file|e|ec|enc|encodedcommand|noni|noninteractive)$'"


# Runs tir with Python directly: quicker than the "tir" launcher of pip, which starts a second
# process on Windows and loads the regular expressions. The folder of the terminal is taken out
# of the path, so that a folder named tir there cannot stand in for the installed package.
SAFE_MAIN = "import sys; sys.path[0] or sys.path.pop(0); from tir.__main__ import main; raise SystemExit(main())"


@dataclass(frozen=True)
class Target:
    """The startup file of a shell."""

    shell: str
    path: Path

    @property
    def name(self) -> str:
        return NAMES[self.shell]


@dataclass(frozen=True)
class Launch:
    """How the startup files run tir.

    ``arguments`` run it when every file of ``requires`` exists; otherwise, and when there is
    nothing to require, the "tir" command of the PATH is run, if there is one.
    """

    arguments: tuple[str, ...]
    requires: tuple[str, ...] = ()

    @property
    def on_path(self) -> bool:
        return self.arguments == ("tir",)


def this_program() -> list[str]:
    """The command that runs this copy of tir."""
    if getattr(sys, "frozen", False):  # a standalone executable
        return [sys.executable]
    main = sys.modules.get("__main__")
    archive = Path(getattr(main, "__file__", "") or "").parent
    if archive.suffix.lower() == ".pyz":  # a zip application
        return [sys.executable, str(archive)]
    return [sys.executable, "-c", SAFE_MAIN]


def command() -> Launch:
    """How the startup files run this copy of tir."""
    if getattr(sys, "frozen", False):
        return Launch((sys.executable,), (sys.executable,))
    launcher = os.environ.get("TIR_COMMAND")  # set by the launcher of the install script
    if launcher:
        return Launch((launcher,), (launcher,))
    if os.name != "nt" and shutil.which("tir"):  # a script that starts at once
        return Launch(("tir",))
    program = this_program()
    if program[1:2] == ["-c"]:
        return Launch(tuple(program), (program[0], str(Path(__file__).resolve().parent / "__main__.py")))
    return Launch(tuple(program), tuple(program))


def _powershell_quote(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def _fish_quote(text: str) -> str:
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def _powershell_quote_all(parts: Sequence[str]) -> str:
    return " ".join(_powershell_quote(part) for part in parts)


def snippet(shell: str, launch: Launch, completion: str | None = None) -> list[str]:
    """The lines that tir adds for a shell, to run ``tir greet``; ``completion`` is a script to load."""
    if shell in ("powershell", "pwsh"):
        # The greeting comes with the first prompt, once the profiles have loaded: PowerShell
        # reports profiles that take more than half a second. The program is started with .NET,
        # which shares the console and, unlike Start-Process -Wait, does not wait for the
        # download that tir may start in the background.
        fallback = "$tirCommand = Get-Command tir -CommandType Application -ErrorAction Ignore"
        from_path = [
            f"if ({fallback}) {{",
            "    $tirStart = New-Object Diagnostics.ProcessStartInfo $tirCommand.Path, 'greet'",
            "}",
        ]
        if launch.on_path:
            choose = from_path
        else:
            found = " -and ".join(f"(Test-Path -LiteralPath {_powershell_quote(path)})" for path in launch.requires)
            program = _powershell_quote(launch.arguments[0])
            arguments = _powershell_quote(subprocess.list2cmdline([*launch.arguments[1:], "greet"]))
            choose = [
                f"if ({found}) {{",
                f"    $tirStart = New-Object Diagnostics.ProcessStartInfo {program}, {arguments}",
                f"}} else{from_path[0]}",
                *from_path[1:],
            ]
        # Tab completion in every interactive session; the greeting only when the output is a terminal.
        load = []
        if completion:
            script = _powershell_quote(completion)
            load = [f"    if (Test-Path -LiteralPath {script}) {{ . {script} }}"]
        wrapper = [
            "$global:tirPrompt = $function:prompt",
            "function global:prompt {",
            "    $function:global:prompt = $global:tirPrompt",
            "    Remove-Variable tirPrompt -Scope Global",
            "    try {",
            "        $tirStart = $null",
            *("        " + line for line in choose),
            "        if ($tirStart) {",
            "            $tirStart.UseShellExecute = $false",
            "            [Diagnostics.Process]::Start($tirStart).WaitForExit()",
            "        }",
            "    } catch {}",
            "    & $function:global:prompt",
            "}",
        ]
        return [
            BEGIN,
            ABOUT,
            UNDO,
            "$tirArguments = [Environment]::GetCommandLineArgs()",
            f"if (($tirArguments -match '^[-/]noe') -or -not ($tirArguments -match {_POWERSHELL_BATCH})) {{",
            *load,
            "    if (-not [Console]::IsOutputRedirected) {",
            *("        " + line for line in wrapper),
            "    }",
            "}",
            "Remove-Variable tirArguments",
            END,
        ]
    if shell == "fish":
        if launch.on_path:
            run = ["        if type -q tir", "            tir greet", "        end"]
        else:
            found = "; and ".join(f"test -e {_fish_quote(path)}" for path in launch.requires)
            run = [
                f"        if {found}",
                "            " + " ".join(_fish_quote(part) for part in launch.arguments) + " greet",
                "        else if type -q tir",
                "            tir greet",
                "        end",
            ]
        return [ABOUT, UNDO, "function fish_greeting", "    if test -t 1", *run, "    end", "end"]
    on_path = "command -v tir >/dev/null 2>&1"
    if launch.on_path:
        line = f"if [ -t 1 ] && {on_path}; then tir greet; fi"
    else:
        found = " && ".join(f"[ -e {shlex.quote(path)} ]" for path in launch.requires)
        greet = " ".join(shlex.quote(part) for part in launch.arguments) + " greet"
        choice = f"if {found}; then {greet}; elif {on_path}; then tir greet; fi"
        line = f"if [ -t 1 ]; then {choice}; fi"
    load = [f"        [ -r {shlex.quote(completion)} ] && . {shlex.quote(completion)}"] if completion else []
    return [BEGIN, ABOUT, UNDO, "case $- in", "    *i*)", *load, f"        {line}", "        ;;", "esac", END]


# Finding the startup files


def _documents() -> Path:
    """The Documents folder of Windows, which may have been moved (for example to OneDrive)."""
    try:
        import ctypes
        import uuid
        from ctypes import wintypes

        class Guid(ctypes.Structure):
            _fields_ = [
                ("data1", wintypes.DWORD),
                ("data2", wintypes.WORD),
                ("data3", wintypes.WORD),
                ("data4", wintypes.BYTE * 8),
            ]

        folder = Guid.from_buffer_copy(uuid.UUID("{FDD39AD0-238F-46AF-ADB4-6C85480369C7}").bytes_le)
        pointer = ctypes.c_wchar_p()
        windll = ctypes.windll  # type: ignore[attr-defined,unused-ignore]
        if windll.shell32.SHGetKnownFolderPath(ctypes.byref(folder), 0, None, ctypes.byref(pointer)) == 0:
            path = pointer.value
            windll.ole32.CoTaskMemFree(pointer)
            if path:
                return Path(path)
    except (AttributeError, OSError, ValueError, ImportError):
        pass
    return Path.home() / "Documents"


def _ask_powershell(executable: str) -> Path | None:
    """The profile of the current user and host, as PowerShell itself reports it."""
    script = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; $PROFILE"
    try:
        result = subprocess.run(
            [executable, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if result.returncode != 0 or not lines or not lines[-1].lower().endswith(".ps1"):
        return None
    return Path(lines[-1])


def _powershell_profile(shell: str) -> Path | None:
    executable = shutil.which("powershell.exe" if shell == "powershell" else "pwsh")
    if executable is None:
        return None
    found = _ask_powershell(executable)
    if found is not None:
        return found
    if os.name == "nt":
        folder = "WindowsPowerShell" if shell == "powershell" else "PowerShell"
        return _documents() / folder / "Microsoft.PowerShell_profile.ps1"
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "powershell" / "Microsoft.PowerShell_profile.ps1"


def _is_macos() -> bool:
    return sys.platform == "darwin"


def _bash_file() -> Path:
    home = Path.home()
    if not _is_macos():
        return home / ".bashrc"
    # A login shell reads the first of these that exists; creating .bash_profile would hide the others.
    for name in (".bash_profile", ".bash_login", ".profile"):
        if (home / name).exists():
            return home / name
    return home / ".bash_profile"


def _zsh_file() -> Path:
    return Path(os.environ.get("ZDOTDIR") or Path.home()) / ".zshrc"


def _fish_file() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "fish" / "conf.d" / "tir.fish"


def startup_file(shell: str) -> Path | None:
    """The startup file of a shell, or None when the shell is not installed (PowerShell)."""
    if shell in ("powershell", "pwsh"):
        return _powershell_profile(shell)
    if shell == "bash":
        return _bash_file()
    if shell == "zsh":
        return _zsh_file()
    if shell == "fish":
        return _fish_file()
    raise ValueError(f"unknown shell {shell!r}")


def _login_shell() -> str:
    return Path(os.environ.get("SHELL") or "").name.lower()


def detect(shells: Sequence[str] | None = None) -> list[Target]:
    """The startup files to change: of the given shells, or of the shells in use here."""
    targets = []
    for shell in shells or SHELLS:
        if not shells and not in_use(shell):
            continue
        path = startup_file(shell)
        if path is not None:
            targets.append(Target(shell, path))
    return targets


def in_use(shell: str) -> bool:
    """Whether a shell seems to be used on this computer."""
    if shell == "powershell":
        return os.name == "nt"
    if shell == "pwsh":
        return shutil.which("pwsh") is not None
    if _login_shell() == shell:
        return True
    if os.name == "nt":  # bash, zsh and fish of Windows (Git, MSYS2) only when asked for
        return False
    if shell == "fish":
        return shutil.which("fish") is not None or _fish_file().parent.parent.is_dir()
    path = startup_file(shell)
    # On macOS, ~/.profile alone does not mean that bash is used.
    return path is not None and path.exists() and path.name != ".profile"


# Changing the files


@dataclass
class _Text:
    content: str
    encoding: str
    bom: bytes
    newline: str


def _read(path: Path, shell: str) -> _Text:
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        newline = "\r\n" if os.name == "nt" and shell in ("powershell", "pwsh") else "\n"
        return _Text("", "utf-8", b"", newline)
    for bom, encoding in (
        (codecs.BOM_UTF8, "utf-8"),
        (codecs.BOM_UTF16_LE, "utf-16-le"),
        (codecs.BOM_UTF16_BE, "utf-16-be"),
    ):
        if raw.startswith(bom):
            content = raw[len(bom) :].decode(encoding, errors="replace")
            break
    else:
        bom = b""
        try:
            content, encoding = raw.decode("utf-8"), "utf-8"
        except UnicodeDecodeError:  # a legacy code page: latin-1 keeps every byte as it is
            content, encoding = raw.decode("latin-1"), "latin-1"
    newline = "\r\n" if "\r\n" in content else "\n"
    return _Text(content, encoding, bom, newline)


def _write(path: Path, text: _Text, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.bom + content.encode(text.encoding))


def _block(lines: list[str]) -> tuple[int, int] | None:
    """The first and last line of the lines of tir, or None."""
    begin = next((index for index, line in enumerate(lines) if line.strip() == BEGIN), None)
    if begin is None:
        return None
    end = next((index for index in range(begin, len(lines)) if lines[index].strip() == END), None)
    return None if end is None else (begin, end)


def is_installed(target: Target) -> bool:
    if target.shell == "fish":
        return target.path.exists()
    text = _read(target.path, target.shell)
    return _block(text.content.splitlines()) is not None


def install(target: Target, launch: Launch, completion: str | None = None) -> str:
    """Adds or updates the lines of tir; returns "added", "updated" or "unchanged"."""
    lines = snippet(target.shell, launch, completion)
    text = _read(target.path, target.shell)
    newline = text.newline
    if target.shell == "fish":
        content = newline.join(lines) + newline
        if text.content == content:
            return "unchanged"
        existed = target.path.exists()
        _write(target.path, text, content)
        return "updated" if existed else "added"
    current = text.content.splitlines()
    found = _block(current)
    if found is not None:
        begin, end = found
        if current[begin : end + 1] == lines:
            return "unchanged"
        content = newline.join([*current[:begin], *lines, *current[end + 1 :]]) + newline
        _write(target.path, text, content)
        return "updated"
    block = newline.join(lines) + newline
    if target.shell == "zsh" and "p10k-instant-prompt" in text.content:
        # Powerlevel10k's instant prompt allows no output after it starts: greet before it.
        content = block + newline + text.content
    else:
        body = text.content
        if body and not body.endswith("\n"):
            body += newline
        content = body + (newline if body.strip() else "") + block
    _write(target.path, text, content)
    return "added"


def uninstall(target: Target) -> bool:
    """Removes the lines of tir; False when they were not there."""
    if target.shell == "fish":
        try:
            target.path.unlink()
        except FileNotFoundError:
            return False
        return True
    text = _read(target.path, target.shell)
    current = text.content.splitlines()
    found = _block(current)
    if found is None:
        return False
    begin, end = found
    before, after = current[:begin], current[end + 1 :]
    if before and not before[-1].strip():
        before = before[:-1]  # the empty line that tir added before its lines
    elif not before and after and not after[0].strip():
        after = after[1:]  # the empty line that tir added after its lines (zsh)
    remaining = [*before, *after]
    if not any(line.strip() for line in remaining):
        target.path.unlink()  # tir had created the file
        return True
    _write(target.path, text, text.newline.join(remaining) + text.newline)
    return True


def execution_policy(shell: str) -> str | None:
    """The execution policy of PowerShell on Windows, when it keeps profiles from running."""
    if os.name != "nt":
        return None
    executable = shutil.which("powershell.exe" if shell == "powershell" else "pwsh")
    if executable is None:
        return None
    try:
        result = subprocess.run(
            [executable, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", "Get-ExecutionPolicy"],
            capture_output=True,
            text=True,
            timeout=60,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    policy = result.stdout.strip()
    return policy if policy in ("Restricted", "AllSigned") else None
