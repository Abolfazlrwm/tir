"""Renders the real output of tir commands as SVG "screenshots" for the README.

    python scripts/screenshots.py [OUTPUT_FOLDER]

Each command is run in this process with colors forced, and its ANSI escape codes are
drawn as SVG text on a terminal window. Nothing here is part of the installed package.
"""

from __future__ import annotations

import contextlib
import datetime
import html
import io
import os
import re
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tir import cli, config, events, greet, jalali, prayer  # noqa: E402
from tir.style import THEME, UNICODE_GLYPHS, Painter  # noqa: E402

FONT_SIZE = 14
CHAR_WIDTH = FONT_SIZE * 0.6
LINE_HEIGHT = FONT_SIZE * 1.4
PADDING = 18
TITLE_BAR = 34
FONT_FAMILY = "ui-monospace, 'Cascadia Mono', 'SF Mono', Menlo, Consolas, 'DejaVu Sans Mono', monospace"

# Tokyo Night
BACKGROUND = "#1a1b26"
FOREGROUND = "#c0caf5"
COLORS = {
    30: "#15161e",
    31: "#f7768e",
    32: "#9ece6a",
    33: "#e0af68",
    34: "#7aa2f7",
    35: "#bb9af7",
    36: "#7dcfff",
    37: "#a9b1d6",
    90: "#565f89",
    91: "#ff8fa3",
    92: "#b9f27c",
    93: "#ffc777",
    94: "#8db0ff",
    95: "#c7a9ff",
    96: "#a4daff",
    97: "#ffffff",
}

# (file name, the command shown, the arguments run); notifications are turned off.
SCREENS: Sequence[tuple[str, str, Sequence[str]]] = (
    ("today", "tir", ("-q", "-H")),
    ("year", "tir year", ("year",)),
    ("holidays", "tir holidays", ("holidays",)),
    ("convert", "tir convert 1405/12/29", ("convert", "1405/12/29")),
    ("azan", "tir azan shiraz", ("azan", "shiraz")),
    ("live", "tir live", ("live", "--once")),
    ("nowruz", "tir nowruz", ("nowruz",)),
)

_ESCAPE = re.compile(r"\033\[([0-9;]*)m")
_WORD = re.compile(r"\S+")
_RIGHT_TO_LEFT = re.compile("[\u0590-\u08ff\ufb1d-\ufefc]")
# Block elements fill their cell, or its top or bottom half, as terminals draw them.
_BLOCKS = {"█": (0.0, 1.0), "▀": (0.0, 0.5), "▄": (0.5, 1.0)}


@dataclass
class Segment:
    text: str
    color: str | None = None
    background: str | None = None
    bold: bool = False
    dim: bool = False


def segments(line: str) -> list[Segment]:
    """Splits a line with ANSI escape codes into styled pieces of text."""
    result: list[Segment] = []
    color: str | None = None
    background: str | None = None
    bold = dim = False
    position = 0
    for match in _ESCAPE.finditer(line):
        if match.start() > position:
            result.append(Segment(line[position : match.start()], color, background, bold, dim))
        for code in [int(part) for part in match.group(1).split(";") if part] or [0]:
            if code == 0:
                color, background, bold, dim = None, None, False, False
            elif code == 1:
                bold = True
            elif code == 2:
                dim = True
            elif code == 22:
                bold = dim = False
            elif code in COLORS:
                color = COLORS[code]
            elif code == 39:
                color = None
            elif 40 <= code <= 47:
                background = COLORS[code - 10]
            elif code == 49:
                background = None
        position = match.end()
    if position < len(line):
        result.append(Segment(line[position:], color, background, bold, dim))
    return result


def capture(arguments: Sequence[str], now: datetime.datetime | None = None) -> str:
    """The colored output of tir with these arguments (at ``now``)."""
    buffer = io.BytesIO()
    stream = io.TextIOWrapper(buffer, encoding="utf-8")
    os.environ["FORCE_COLOR"] = "1"
    with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(io.StringIO()):
        cli.main(list(arguments), now=now)
        stream.flush()
    return buffer.getvalue().decode("utf-8")


def greeting(now: datetime.datetime | None = None, width: int = 80) -> str:
    """The colored greeting of a new terminal, with an example event three days later."""
    now = now or datetime.datetime.now()
    birthday = jalali.from_gregorian(now.date() + datetime.timedelta(days=3))
    previous = os.environ.get("TIR_CONFIG_DIR")
    with tempfile.TemporaryDirectory() as folder:
        os.environ["TIR_CONFIG_DIR"] = folder
        config.forget()
        try:
            line = f"yearly {birthday[0] - 29}/{birthday[1]:02d}/{birthday[2]:02d} Sara's birthday"
            events.add(events.parse_line(line))
            paint = Painter(THEME, UNICODE_GLYPHS)
            return greet.run(now, prayer.default_city(), paint, width=width, background=False, save=False)
        finally:
            if previous is None:
                os.environ.pop("TIR_CONFIG_DIR", None)
            else:
                os.environ["TIR_CONFIG_DIR"] = previous
            config.forget()


def _text(piece: Segment, x: float, y: float, text: str, anchor: str = "") -> str:
    attributes = [f'x="{x:.1f}"', f'y="{y:.1f}"', f'fill="{piece.color or FOREGROUND}"']
    if piece.bold:
        attributes.append('font-weight="bold"')
    if piece.dim:
        attributes.append('opacity="0.62"')
    if anchor:
        attributes.append(f'text-anchor="{anchor}" direction="rtl"')
    else:  # each word exactly in its terminal cells, whatever the font
        attributes.append(f'textLength="{len(text) * CHAR_WIDTH:.1f}" lengthAdjust="spacingAndGlyphs"')
    return "<text {}>{}</text>".format(" ".join(attributes), html.escape(text))


def svg(command: str, output: str) -> str:
    """A terminal window with a command and its output; without a command, a terminal that has
    just opened, with the output above the prompt."""
    if command:
        lines = [f"\x1b[32m$\x1b[0m \x1b[1m{command}\x1b[0m", *output.rstrip("\n").split("\n")]
    else:
        lines = [*output.rstrip("\n").split("\n"), "\x1b[32m$\x1b[0m \u2588"]
    width_chars = max(len(_ESCAPE.sub("", line)) for line in lines)
    width = int(PADDING * 2 + width_chars * CHAR_WIDTH)
    height = int(TITLE_BAR + PADDING * 2 + len(lines) * LINE_HEIGHT)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        f'<rect width="{width}" height="{height}" rx="10" fill="{BACKGROUND}"/>',
        '<circle cx="20" cy="17" r="6" fill="#ff5f57"/>',
        '<circle cx="40" cy="17" r="6" fill="#febc2e"/>',
        '<circle cx="60" cy="17" r="6" fill="#28c840"/>',
        f'<g font-family="{FONT_FAMILY}" font-size="{FONT_SIZE}">',
    ]
    for row, line in enumerate(lines):
        y = TITLE_BAR + PADDING + row * LINE_HEIGHT
        baseline = y + FONT_SIZE + 1
        column = 0
        for piece in segments(line):
            x = PADDING + column * CHAR_WIDTH
            length = len(piece.text)
            if piece.background:
                width = length * CHAR_WIDTH
                parts.append(
                    f'<rect x="{x:.1f}" y="{y + 2:.1f}" width="{width:.1f}" height="{LINE_HEIGHT:.1f}" '
                    f'fill="{piece.background}"/>'
                )
            if _RIGHT_TO_LEFT.search(piece.text):  # Persian text: one piece, from its right end
                end = PADDING + (column + len(piece.text.rstrip())) * CHAR_WIDTH
                parts.append(_text(piece, end, baseline, piece.text.strip(), anchor="end"))
            else:
                for offset, character in enumerate(piece.text):
                    if character in _BLOCKS:
                        top, bottom = _BLOCKS[character]
                        parts.append(
                            f'<rect x="{x + offset * CHAR_WIDTH:.1f}" y="{y + 2 + top * LINE_HEIGHT:.1f}" '
                            f'width="{CHAR_WIDTH + 0.6:.1f}" height="{(bottom - top) * LINE_HEIGHT + 0.6:.1f}" '
                            f'fill="{piece.color or FOREGROUND}"/>'
                        )
                text = "".join(" " if character in _BLOCKS else character for character in piece.text)
                for word in _WORD.finditer(text):
                    word_x = PADDING + (column + word.start()) * CHAR_WIDTH
                    parts.append(_text(piece, word_x, baseline, word.group()))
            column += length
    parts += ["</g>", "</svg>"]
    return "\n".join(parts) + "\n"


def main(folder: str = "docs") -> None:
    target = ROOT / folder
    target.mkdir(parents=True, exist_ok=True)
    for name, command, arguments in SCREENS:
        output = capture(arguments)
        path = target / f"{name}.svg"
        path.write_text(svg(command, output), encoding="utf-8", newline="\n")
        print("wrote", path)
    path = target / "greet.svg"
    path.write_text(svg("", greeting(width=84)), encoding="utf-8", newline="\n")
    print("wrote", path)


if __name__ == "__main__":
    main(*sys.argv[1:])
