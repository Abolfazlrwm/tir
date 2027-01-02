"""Colors and drawing characters, and what the terminal supports."""

from __future__ import annotations

import os
import sys

TYPE_CHECKING = False  # typing is not loaded: the quick greeting uses this module
if TYPE_CHECKING:
    from typing import TextIO

RESET = "\033[0m"

# The theme: ANSI escape codes for each part of the output. Edit them to change colors.
THEME: dict[str, str] = {
    "label": "\033[2m",  # dim
    "weekday": "\033[1;34m",  # blue
    "day": "\033[1;36m",  # cyan
    "month_name": "\033[1;35m",  # magenta
    "month": "\033[1;33m",  # yellow
    "year": "\033[36m",  # cyan
    "spring": "\033[1;32m",  # green
    "summer": "\033[1;31m",  # red
    "autumn": "\033[1;33m",  # yellow
    "winter": "\033[1;36m",  # cyan
    "time": "\033[1;31m",  # red
    "title": "\033[1m",  # bold
    "header": "\033[1;36m",  # bold cyan: names of the week days
    "border": "\033[2m",  # dim
    "normal": "\033[1m",  # bold, in the terminal's own color (dark and light themes)
    "other_month": "\033[90m",  # grey: days of the previous and next months
    "holiday": "\033[1;31m",  # red: Fridays and official holidays
    "today": "\033[1;32m",  # green
    "today_cell": "\033[1;30;42m",  # black on green
    "small": "\033[2m",  # dim: Hijri and Gregorian day numbers
    "accent": "\033[1;35m",  # magenta
    "good": "\033[1;32m",  # green
    "bar_done": "\033[32m",  # green
    "bar_todo": "\033[90m",  # grey
    "note": "\033[90m",  # grey
    "link": "\033[36m",  # cyan
    "selected_cell": "\033[1;30;45m",  # black on magenta: the day chosen in tir browse
}


def _palette(blue: str, cyan: str, magenta: str, yellow: str, green: str, red: str, grey: str) -> dict[str, str]:
    """A theme from seven colors of 256 ("38;5;N")."""

    def color(code: str, bold: bool = False) -> str:
        return f"\033[{'1;' if bold else ''}38;5;{code}m"

    def cell(code: str) -> str:
        return f"\033[1;38;5;16;48;5;{code}m"

    return {
        "label": "\033[2m",
        "weekday": color(blue, True),
        "day": color(cyan, True),
        "month_name": color(magenta, True),
        "month": color(yellow, True),
        "year": color(cyan),
        "spring": color(green, True),
        "summer": color(red, True),
        "autumn": color(yellow, True),
        "winter": color(cyan, True),
        "time": color(red, True),
        "title": "\033[1m",
        "header": color(cyan, True),
        "border": color(grey),
        "normal": "\033[1m",
        "other_month": color(grey),
        "holiday": color(red, True),
        "today": color(green, True),
        "today_cell": cell(green),
        "small": "\033[2m",
        "accent": color(magenta, True),
        "good": color(green, True),
        "bar_done": color(green),
        "bar_todo": color(grey),
        "note": color(grey),
        "link": color(cyan),
        "selected_cell": cell(magenta),
    }


# Without colors: bold, dim, underline and reverse only, for any background.
MONO: dict[str, str] = dict.fromkeys(THEME, "\x1b[1m")
MONO.update(
    {
        "label": "\033[2m",
        "border": "\033[2m",
        "other_month": "\033[2m",
        "small": "\033[2m",
        "note": "\033[2m",
        "bar_todo": "\033[2m",
        "holiday": "\033[1;4m",
        "summer": "\033[1;4m",
        "time": "\033[1;4m",
        "today_cell": "\033[7m",
        "selected_cell": "\033[1;4;7m",
        "link": "\033[4m",
    }
)

THEMES: dict[str, dict[str, str]] = {
    "default": THEME,
    "nord": _palette(blue="110", cyan="116", magenta="139", yellow="222", green="150", red="174", grey="60"),
    "dracula": _palette(blue="141", cyan="117", magenta="212", yellow="228", green="84", red="203", grey="61"),
    "gruvbox": _palette(blue="109", cyan="108", magenta="175", yellow="214", green="142", red="167", grey="245"),
    "mono": MONO,
}

UNICODE_GLYPHS: dict[str, str] = {
    "top_left": "╭",
    "top_right": "╮",
    "bottom_left": "╰",
    "bottom_right": "╯",
    "horizontal": "─",
    "vertical": "│",
    "top_tee": "┬",
    "bottom_tee": "┴",
    "left_tee": "├",
    "right_tee": "┤",
    "cross": "┼",
    "bar_done": "━",
    "bar_todo": "─",
    "dot": "·",
    "arrow": "→",
    "dash": "–",
    "bar": "▌",
    "bar_end": "▐",
    "ok": "✓",
}
ASCII_GLYPHS: dict[str, str] = {
    "top_left": "+",
    "top_right": "+",
    "bottom_left": "+",
    "bottom_right": "+",
    "horizontal": "-",
    "vertical": "|",
    "top_tee": "+",
    "bottom_tee": "+",
    "left_tee": "+",
    "right_tee": "+",
    "cross": "+",
    "bar_done": "#",
    "bar_todo": "-",
    "dot": "|",
    "arrow": "->",
    "dash": "-",
    "bar": "|",
    "bar_end": "|",
    "ok": "+",
}


class Painter:
    """Wraps text in the escape codes of a style; leaves it as is without a theme.

    ``persian`` is "visual" for terminals that cannot write right to left (see ``tir.persian``).
    """

    def __init__(
        self, theme: dict[str, str] | None = None, glyphs: dict[str, str] | None = None, persian: str = "logical"
    ):
        self.theme = theme
        self.glyphs = glyphs or UNICODE_GLYPHS
        self.persian = persian

    def fa(self, text: str) -> str:
        """Persian text as this terminal can show it."""
        if self.persian != "visual":
            return text
        from .persian import display

        return display(text, "visual")

    @property
    def colored(self) -> bool:
        return bool(self.theme)

    @property
    def unicode(self) -> bool:
        return self.glyphs is UNICODE_GLYPHS

    def __call__(self, text: str, style: str) -> str:
        code = self.theme.get(style, "") if self.theme else ""
        return code + text + RESET if code and text else text

    def glyph(self, name: str) -> str:
        return self.glyphs[name]


def enable_windows_ansi() -> bool:
    """Turns on ANSI escape codes in a Windows console; False when that is not possible."""
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined,unused-ignore]
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = wintypes.DWORD()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        enable_virtual_terminal_processing = 0x0004
        if mode.value & enable_virtual_terminal_processing:
            return True
        return bool(kernel32.SetConsoleMode(handle, mode.value | enable_virtual_terminal_processing))
    except (AttributeError, OSError, ImportError):
        return False


def use_colors(wanted: bool, stream: TextIO | None = None) -> bool:
    """Colors are used in a terminal unless NO_COLOR is set; FORCE_COLOR forces them."""
    stream = stream or sys.stdout
    if not wanted or os.environ.get("NO_COLOR"):
        return False
    forced = bool(os.environ.get("FORCE_COLOR"))
    if not forced:
        is_terminal = getattr(stream, "isatty", lambda: False)()
        if not is_terminal or os.environ.get("TERM") == "dumb":
            return False
    if os.name == "nt":
        return enable_windows_ansi() or forced
    return True


def supports_unicode(stream: TextIO | None = None) -> bool:
    """Whether the output can show the box-drawing characters."""
    stream = stream or sys.stdout
    encoding = getattr(stream, "encoding", None) or "ascii"
    try:
        "".join(UNICODE_GLYPHS.values()).encode(encoding)
    except (UnicodeEncodeError, LookupError):
        return False
    return True


def painter(
    colors: bool = True,
    unicode: bool = True,
    stream: TextIO | None = None,
    theme: str = "default",
    persian: str = "auto",
) -> Painter:
    """A painter for the output: colors, Unicode and visual Persian when wanted and supported.

    Persian text is written in visual order only on a terminal; files and pipes get it as it is.
    """
    stream = stream or sys.stdout
    palette = THEMES.get(theme, THEME) if use_colors(colors, stream) else None
    glyphs = UNICODE_GLYPHS if unicode and supports_unicode(stream) else ASCII_GLYPHS
    mode = "logical"
    if getattr(stream, "isatty", lambda: False)():
        from .persian import terminal_mode

        mode = terminal_mode(persian)
    return Painter(palette, glyphs, mode)


def prepare_output() -> None:
    """Never fail on characters that the output encoding cannot represent."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:  # noqa: SIM105 (contextlib takes a while to load, and the greeting must be quick)
                reconfigure(errors="replace")
            except (ValueError, OSError):
                pass
