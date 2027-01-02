"""Draws docs/demo.gif: an animated terminal that runs a few tir commands.

    python -m pip install pillow
    python scripts/demo.py [OUTPUT]

The output of each command is the real, colored output of tir, drawn with a monospace font
(Cascadia Mono, Consolas or DejaVu Sans Mono). ffmpeg makes a sharper and smaller GIF when it
is installed; otherwise Pillow writes the GIF. Nothing here is part of the installed package.
"""

from __future__ import annotations

import datetime
import io
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))

from screenshots import BACKGROUND, FOREGROUND, GHAZAL, ROOT, capture, greeting, segments

# (the command typed, the arguments run, frames to show the output, seconds of a live view);
# notifications are off, and "live --once" draws one second of the dashboard.
SCENES: Sequence[tuple[str, Sequence[str], int, int]] = (
    ("tir", ("-q", "-H"), 48, 0),
    ("tir live", ("live", "--once"), 0, 6),
    ("tir agenda", ("agenda",), 44, 0),
    ("tir browse 1405/11/22", ("browse", "1405/11/22"), 40, 0),
    ("tir fal", ("fal",), 50, 0),
    ("tir azan gonabad --fa", ("azan", "gonabad", "--fa"), 36, 0),
    (
        'tir -f "{date} {weekday_en} | Nowruz in {nowruz} days"',
        ("-f", "{date} {weekday_en} | Nowruz in {nowruz} days"),
        36,
        0,
    ),
)
PERSIAN_FONT_FILES = (
    "C:/Windows/Fonts/tahoma.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Supplemental/Tahoma.ttf",
)
FONT_SIZE = 15
LINE_HEIGHT = 20
PADDING = 18
TITLE_BAR = 34
FPS = 12
TYPING_FRAMES_PER_CHARACTER = 1
PAUSE_FRAMES = 5
GREETING_FRAMES = 40  # the greeting of a new terminal
FONT_FILES = (
    "C:/Windows/Fonts/CascadiaMono.ttf",
    "C:/Windows/Fonts/consola.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/System/Library/Fonts/Menlo.ttc",
)
PROMPT_COLOR = "#9ece6a"
# Box-drawing characters are drawn as lines that fill their cell, as terminals do:
# which of the four arms (left, right, up, down) each character has.
BOX_ARMS = {
    "─": "lr",
    "━": "lr",
    "│": "ud",
    "┼": "lrud",
    "├": "rud",
    "┤": "lud",
    "┬": "lrd",
    "┴": "lru",
    "╭": "rd",
    "╮": "ld",
    "╰": "ru",
    "╯": "lu",
}
ROUNDED = {"╭", "╮", "╰", "╯"}
# Block elements fill their cell, or its top or bottom half.
BLOCKS = {"█": (0.0, 1.0), "▀": (0.0, 0.5), "▄": (0.5, 1.0)}


def _font(bold: bool) -> ImageFont.FreeTypeFont:
    for path in FONT_FILES:
        if Path(path).exists():
            font = ImageFont.truetype(path, FONT_SIZE)
            try:
                font.set_variation_by_name("Bold" if bold else "Regular")
            except (OSError, ValueError):
                if bold and path.endswith("consola.ttf"):
                    font = ImageFont.truetype(path.replace("consola", "consolab"), FONT_SIZE)
            return font
    raise SystemExit("no monospace font found")


REGULAR = _font(False)
BOLD = _font(True)
CELL = REGULAR.getlength("M")
# The joined forms of Persian letters, drawn one in each cell as terminals do.
PERSIAN = next((ImageFont.truetype(path, FONT_SIZE + 1) for path in PERSIAN_FONT_FILES if Path(path).exists()), REGULAR)


def _is_persian(character: str) -> bool:
    return "\u0600" <= character <= "\u06ff" or "\ufb50" <= character <= "\ufeff"


def _rgb(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def _dim(color: str) -> tuple[int, int, int]:
    base, background = _rgb(color), _rgb(BACKGROUND)
    red, green, blue = (round(0.62 * value + 0.38 * back) for value, back in zip(base, background, strict=True))
    return red, green, blue


class Terminal:
    def __init__(self, columns: int, rows: int):
        self.columns, self.rows = columns, rows
        self.width = int(PADDING * 2 + columns * CELL)
        self.height = TITLE_BAR + PADDING * 2 + rows * LINE_HEIGHT

    @staticmethod
    def _box(draw: ImageDraw.ImageDraw, character: str, x: float, y: float, fill: tuple[int, int, int]) -> None:
        arms = BOX_ARMS[character]
        width = 3 if character == "━" else 1
        center_x, center_y = round(x + CELL / 2), round(y + LINE_HEIGHT / 2)
        left, right, top, bottom = round(x), round(x + CELL), round(y), round(y + LINE_HEIGHT)
        if character in ROUNDED:
            radius = 5
            horizontal = (center_x + radius, right) if "r" in arms else (left, center_x - radius)
            vertical = (center_y + radius, bottom) if "d" in arms else (top, center_y - radius)
            draw.line((horizontal[0], center_y, horizontal[1], center_y), fill=fill, width=width)
            draw.line((center_x, vertical[0], center_x, vertical[1]), fill=fill, width=width)
            box_x = center_x if "r" in arms else center_x - 2 * radius
            box_y = center_y if "d" in arms else center_y - 2 * radius
            start = {"rd": 180, "ld": 270, "ru": 90, "lu": 0}[arms]
            draw.arc((box_x, box_y, box_x + 2 * radius, box_y + 2 * radius), start, start + 90, fill=fill, width=width)
            return
        if "l" in arms:
            draw.line((left, center_y, center_x, center_y), fill=fill, width=width)
        if "r" in arms:
            draw.line((center_x, center_y, right, center_y), fill=fill, width=width)
        if "u" in arms:
            draw.line((center_x, top, center_x, center_y), fill=fill, width=width)
        if "d" in arms:
            draw.line((center_x, center_y, center_x, bottom), fill=fill, width=width)

    def frame(self, lines: Sequence[str], cursor: tuple[int, int] | None = None) -> Image.Image:
        image = Image.new("RGB", (self.width, self.height), "#0f1017")
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((0, 0, self.width - 1, self.height - 1), radius=12, fill=BACKGROUND)
        for index, color in enumerate(("#ff5f57", "#febc2e", "#28c840")):
            x = 20 + index * 20
            draw.ellipse((x - 6, 11, x + 6, 23), fill=color)
        title = "tir"
        draw.text(((self.width - REGULAR.getlength(title)) / 2, 9), title, fill="#565f89", font=REGULAR)
        for row, line in enumerate(lines[: self.rows]):
            y = TITLE_BAR + PADDING + row * LINE_HEIGHT
            column = 0
            for piece in segments(line):
                x = PADDING + column * CELL
                if piece.background:
                    draw.rectangle((x, y, x + len(piece.text) * CELL, y + LINE_HEIGHT - 1), fill=piece.background)
                color = piece.color or FOREGROUND
                fill = _dim(color) if piece.dim else _rgb(color)
                text = "".join(
                    " " if character in BOX_ARMS or character in BLOCKS else character for character in piece.text
                )
                if any(_is_persian(character) for character in text):
                    for offset, character in enumerate(text):
                        if character != " ":
                            font = PERSIAN if _is_persian(character) else BOLD if piece.bold else REGULAR
                            left = x + offset * CELL + (CELL - font.getlength(character)) / 2
                            draw.text((left, y + 1), character, fill=fill, font=font)
                elif text.strip():
                    draw.text((x, y + 2), text, fill=fill, font=BOLD if piece.bold else REGULAR)
                for offset, character in enumerate(piece.text):
                    if character in BOX_ARMS:
                        self._box(draw, character, x + offset * CELL, y, fill)
                    elif character in BLOCKS:
                        top, bottom = BLOCKS[character]
                        left = x + offset * CELL
                        draw.rectangle(
                            (
                                round(left),
                                round(y + top * LINE_HEIGHT),
                                round(left + CELL) - 1,
                                round(y + bottom * LINE_HEIGHT) - 1,
                            ),
                            fill=fill,
                        )
                column += len(piece.text)
        if cursor is not None:
            column, row = cursor
            x, y = PADDING + column * CELL, TITLE_BAR + PADDING + row * LINE_HEIGHT
            draw.rectangle((x, y + 2, x + CELL - 1, y + LINE_HEIGHT - 2), fill="#c0caf5")
        return image


def _prompt(text: str) -> str:
    return f"\033[32m$\033[0m \033[1m{text}\033[0m"


def frames() -> list[Image.Image]:
    from unittest import mock

    from tir import fal

    now = datetime.datetime.now().replace(microsecond=0)
    outputs: list[list[list[str]]] = []  # for each scene, one screen per second (one for most)
    os.environ["COLUMNS"] = "96"  # the width of tir fal and tir agenda
    # the first ghazal, not one at random; and tir browse draws one screen, as without a keyboard
    with mock.patch.object(fal, "fetch", return_value=GHAZAL), mock.patch("sys.stdin", io.StringIO()):
        for _, arguments, _, seconds in SCENES:
            moments = [now + datetime.timedelta(seconds=second) for second in range(max(1, seconds))]
            screens = [capture(arguments, moment, visual=True).rstrip("\n").split("\n") for moment in moments]
            outputs.append(screens)
    lines = [line for screens in outputs for screen in screens for line in screen]
    widths = [len("".join(segment.text for segment in segments(line))) for line in lines]
    columns = max(max(widths), max(len(command) for command, *_ in SCENES) + 2) + 1
    rows = max(len(screen) for screens in outputs for screen in screens) + 3  # command, output, blank, prompt
    terminal = Terminal(columns, rows)
    images: list[Image.Image] = []
    # A new terminal opens and greets; then the commands are typed.
    welcome = greeting(now, width=columns).split("\n")
    images += [terminal.frame([*welcome, _prompt("")], cursor=(2, len(welcome)))] * GREETING_FRAMES
    start = 0  # the first frame that shows the output of the first command
    for (command, _, hold, seconds), screens in zip(SCENES, outputs, strict=True):
        above = welcome if not start else []  # the first command is typed below the greeting
        for length in range(len(command) + 1):
            for _ in range(TYPING_FRAMES_PER_CHARACTER):
                images.append(terminal.frame([*above, _prompt(command[:length])], cursor=(2 + length, len(above))))
        images += [terminal.frame([*above, _prompt(command)], cursor=(2 + len(command), len(above)))] * PAUSE_FRAMES
        start = start or len(images)
        if seconds:  # a live view: the screen is cleared and redrawn every second
            for screen in screens:
                images += [terminal.frame(screen)] * FPS
            continue
        screen = [_prompt(command), *screens[0], "", _prompt("")]
        images += [terminal.frame(screen, cursor=(2, len(screen) - 1))] * hold
    # Begin with the calendar on screen, so that the first frame (and any still preview) shows it.
    return images[start:] + images[:start]


def write_gif(images: list[Image.Image], target: Path) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        # One palette for every frame keeps the colors exact and the same in all frames.
        distinct = list({image.tobytes(): image for image in images}.values())
        sample = Image.new("RGB", (images[0].width, images[0].height * len(distinct)))
        for index, image in enumerate(distinct):
            sample.paste(image, (0, index * image.height))
        palette = sample.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        frames = [image.quantize(palette=palette, dither=Image.Dither.NONE) for image in images]
        frames[0].save(target, save_all=True, append_images=frames[1:], duration=1000 // FPS, loop=0, optimize=False)
        return
    with tempfile.TemporaryDirectory() as folder:
        for index, image in enumerate(images):
            image.save(Path(folder) / f"frame{index:05d}.png")
        filters = (
            "split[a][b];[a]palettegen=max_colors=96:stats_mode=full[p];"
            "[b][p]paletteuse=dither=none:diff_mode=rectangle"
        )
        subprocess.run(
            [
                ffmpeg,
                "-loglevel",
                "error",
                "-y",
                "-framerate",
                str(FPS),
                "-i",
                str(Path(folder) / "frame%05d.png"),
                "-vf",
                filters,
                "-loop",
                "0",
                str(target),
            ],
            check=True,
        )


def main(output: str = "docs/demo.gif") -> None:
    target = ROOT / output
    images = frames()
    write_gif(images, target)
    print(f"wrote {target} ({len(images)} frames, {target.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main(*sys.argv[1:])
