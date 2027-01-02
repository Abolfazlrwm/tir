"""Renders the real output of tir commands as SVG "screenshots" for the README.

    python scripts/screenshots.py [OUTPUT_FOLDER]

Each command is run in this process with colors forced, and its ANSI escape codes are
drawn as SVG text on a terminal window. Nothing here is part of the installed package.
"""

from __future__ import annotations

import contextlib
import dataclasses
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
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tir import cli, config, events, fal, greet, jalali, prayer  # noqa: E402
from tir.persian import width as cells  # noqa: E402
from tir.style import THEME, UNICODE_GLYPHS, Painter  # noqa: E402

FONT_SIZE = 14
CHAR_WIDTH = FONT_SIZE * 0.6
LINE_HEIGHT = FONT_SIZE * 1.4
PADDING = 18
TITLE_BAR = 34
FONT_FAMILY = "ui-monospace, 'Cascadia Mono', 'SF Mono', Menlo, Consolas, 'DejaVu Sans Mono', monospace"
PERSIAN_FONT_FAMILY = "Vazirmatn, Tahoma, 'Segoe UI', 'Noto Sans Arabic', 'Geeza Pro', sans-serif"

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
    ("browse", "tir browse 1405/11/22", ("browse", "1405/11/22")),
    ("fal", "tir fal", ("fal",)),
    ("themes", "tir themes", ("themes",)),
    ("agenda", "tir agenda", ("agenda",)),
)

# tir fal asks ganjoor.net for a ghazal at random; the screenshot shows the first one.
GHAZAL = fal.Ghazal(
    "غزل شمارهٔ ۱",
    [
        ("الا یا ایها الساقی ادر کاسا و ناولها", "که عشق آسان نمود اول ولی افتاد مشکل\u200cها"),
        ("به بوی نافه\u200cای کاخر صبا زان طره بگشاید", "ز تاب جعد مشکینش چه خون افتاد در دل\u200cها"),
        ("مرا در منزل جانان چه امن عیش چون هر دم", "جرس فریاد می\u200cدارد که بربندید محمل\u200cها"),
        ("به می سجاده رنگین کن گرت پیر مغان گوید", "که سالک بی\u200cخبر نبود ز راه و رسم منزل\u200cها"),
        ("شب تاریک و بیم موج و گردابی چنین هایل", "کجا دانند حال ما سبکباران ساحل\u200cها"),
        ("همه کارم ز خود کامی به بدنامی کشید آخر", "نهان کی ماند آن رازی کز او سازند محفل\u200cها"),
        ("حضوری گر همی\u200cخواهی از او غایب مشو حافظ", "متی ما تلق من تهوی دع الدنیا و اهملها"),
    ],
    "https://ganjoor.net/hafez/ghazal/sh1",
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
    underline: bool = False


def xterm(number: int) -> str:
    """One of the 256 colors of xterm ("38;5;N")."""
    if number < 16:
        return COLORS[30 + number if number < 8 else 82 + number]
    if number < 232:
        levels = (0, 95, 135, 175, 215, 255)
        number -= 16
        red, green, blue = levels[number // 36], levels[number // 6 % 6], levels[number % 6]
        return f"#{red:02x}{green:02x}{blue:02x}"
    grey = 8 + 10 * (number - 232)
    return f"#{grey:02x}{grey:02x}{grey:02x}"


@dataclass
class _Style:
    color: str | None = None
    background: str | None = None
    bold: bool = False
    dim: bool = False
    underline: bool = False
    reverse: bool = False

    def segment(self, text: str) -> Segment:
        color, background = self.color, self.background
        if self.reverse:
            color, background = background or BACKGROUND, color or FOREGROUND
        return Segment(text, color, background, self.bold, self.dim, self.underline)

    def apply(self, codes: list[int]) -> None:
        index = 0
        while index < len(codes):
            code = codes[index]
            if code in (38, 48) and index + 2 < len(codes) and codes[index + 1] == 5:
                if code == 38:
                    self.color = xterm(codes[index + 2])
                else:
                    self.background = xterm(codes[index + 2])
                index += 3
                continue
            if code == 0:
                self.color = self.background = None
                self.bold = self.dim = self.underline = self.reverse = False
            elif code == 1:
                self.bold = True
            elif code == 2:
                self.dim = True
            elif code == 4:
                self.underline = True
            elif code == 7:
                self.reverse = True
            elif code == 22:
                self.bold = self.dim = False
            elif code == 24:
                self.underline = False
            elif code == 27:
                self.reverse = False
            elif code in COLORS:
                self.color = COLORS[code]
            elif code == 39:
                self.color = None
            elif 40 <= code <= 47:
                self.background = COLORS[code - 10]
            elif code == 49:
                self.background = None
            index += 1


def segments(line: str) -> list[Segment]:
    """Splits a line with ANSI escape codes into styled pieces of text."""
    result: list[Segment] = []
    style = _Style()
    position = 0
    for match in _ESCAPE.finditer(line):
        if match.start() > position:
            result.append(style.segment(line[position : match.start()]))
        style.apply([int(part) for part in match.group(1).split(";") if part] or [0])
        position = match.end()
    if position < len(line):
        result.append(style.segment(line[position:]))
    return result


def placed(line: str, mirror: bool = True) -> list[tuple[int, Segment]]:
    """The pieces of a line and their first cells. With ``mirror``, a line of right-to-left text
    only, such as a couplet in two columns, is written from the right, as terminals that handle
    Persian do."""
    pieces: list[tuple[int, Segment]] = []
    column = 0
    for piece in segments(line):
        pieces.append((column, piece))
        column += cells(piece.text)
    written = [piece for _, piece in pieces if piece.text.strip()]
    if not mirror or len(written) < 2 or not all(_RIGHT_TO_LEFT.search(piece.text) for piece in written):
        return pieces
    mirrored = []
    for start, piece in pieces:
        leading = len(piece.text) - len(piece.text.lstrip())
        trailing = len(piece.text) - len(piece.text.rstrip())
        text = " " * trailing + piece.text.strip() + " " * leading
        mirrored.append((column - start - cells(piece.text), dataclasses.replace(piece, text=text)))
    return sorted(mirrored, key=lambda item: item[0])


class _Terminal(io.TextIOWrapper):
    """An output that passes for a terminal: tir then writes Persian in visual order itself."""

    def isatty(self) -> bool:
        return True


def capture(arguments: Sequence[str], now: datetime.datetime | None = None, visual: bool = False) -> str:
    """The colored output of tir with these arguments (at ``now``); ``visual``: as on a terminal
    that cannot write right to left, such as Windows Terminal."""
    buffer = io.BytesIO()
    stream = (_Terminal if visual else io.TextIOWrapper)(buffer, encoding="utf-8")
    os.environ["FORCE_COLOR"] = "1"
    with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(io.StringIO()):
        cli.main(list(arguments), now=now)
        stream.flush()
    return buffer.getvalue().decode("utf-8")


def greeting(now: datetime.datetime | None = None, width: int = 80, language: str = "en") -> str:
    """The colored greeting of a new terminal, with an example event three days later; a Persian
    one (``language`` "fa") is laid out as on a terminal that cannot write right to left."""
    now = now or datetime.datetime.now()
    birthday = jalali.from_gregorian(now.date() + datetime.timedelta(days=3))
    previous = os.environ.get("TIR_CONFIG_DIR")
    with tempfile.TemporaryDirectory() as folder:
        os.environ["TIR_CONFIG_DIR"] = folder
        config.forget()
        try:
            title = "تولد سارا" if language == "fa" else "Sara's birthday"
            line = f"yearly {birthday[0] - 29}/{birthday[1]:02d}/{birthday[2]:02d} {title}"
            events.add(events.parse_line(line))
            config.save("language", language)
            paint = Painter(THEME, UNICODE_GLYPHS, "visual" if language == "fa" else "logical")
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
    if piece.underline:
        attributes.append('text-decoration="underline"')
    if anchor:
        # Persian: the letters are put right to left all the same, a little larger than Latin ones
        attributes.append(f'text-anchor="{anchor}" font-size="{FONT_SIZE + 2}" font-family="{PERSIAN_FONT_FAMILY}"')
    else:  # each word exactly in its terminal cells, whatever the font
        attributes.append(f'textLength="{len(text) * CHAR_WIDTH:.1f}" lengthAdjust="spacingAndGlyphs"')
    return "<text {}>{}</text>".format(" ".join(attributes), html.escape(text))


def svg(command: str, output: str, visual: bool = False) -> str:
    """A terminal window with a command and its output; without a command, a terminal that has
    just opened, with the output above the prompt. ``visual`` output has its Persian in visual
    order already (see ``capture``): each letter is drawn in its own cell, as terminals do."""
    if command:
        lines = [f"\x1b[32m$\x1b[0m \x1b[1m{command}\x1b[0m", *output.rstrip("\n").split("\n")]
    else:
        lines = [*output.rstrip("\n").split("\n"), "\x1b[32m$\x1b[0m \u2588"]
    width_chars = max(cells(_ESCAPE.sub("", line)) for line in lines)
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
        for column, piece in placed(line, mirror=not visual):
            x = PADDING + column * CHAR_WIDTH
            length = cells(piece.text)
            if piece.background:
                width = length * CHAR_WIDTH
                parts.append(
                    f'<rect x="{x:.1f}" y="{y + 2:.1f}" width="{width:.1f}" height="{LINE_HEIGHT:.1f}" '
                    f'fill="{piece.background}"/>'
                )
            if visual and _RIGHT_TO_LEFT.search(piece.text):
                for offset, character in enumerate(piece.text):
                    if character != " ":
                        cell = PADDING + (column + offset + 0.5) * CHAR_WIDTH
                        parts.append(_text(piece, cell, baseline, character, anchor="middle"))
            elif _RIGHT_TO_LEFT.search(piece.text):
                # Persian text: one piece, as its letters join, in the middle of its cells
                leading = len(piece.text) - len(piece.text.lstrip())
                middle = PADDING + (column + leading + cells(piece.text.strip()) / 2) * CHAR_WIDTH
                parts.append(_text(piece, middle, baseline, piece.text.strip(), anchor="middle"))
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
    parts += ["</g>", "</svg>"]
    return "\n".join(parts) + "\n"


def main(folder: str = "docs") -> None:
    target = ROOT / folder
    target.mkdir(parents=True, exist_ok=True)
    os.environ["COLUMNS"] = "100"  # the width of tir fal
    for name, command, arguments in SCREENS:
        with mock.patch.object(fal, "fetch", return_value=GHAZAL):
            output = capture(arguments)
        path = target / f"{name}.svg"
        path.write_text(svg(command, output), encoding="utf-8", newline="\n")
        print("wrote", path)
    path = target / "greet.svg"
    path.write_text(svg("", greeting(width=84)), encoding="utf-8", newline="\n")
    print("wrote", path)
    path = target / "greet-fa.svg"
    path.write_text(svg("", greeting(width=84, language="fa"), visual=True), encoding="utf-8", newline="\n")
    print("wrote", path)


if __name__ == "__main__":
    main(*sys.argv[1:])
