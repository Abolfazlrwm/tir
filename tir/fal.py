"""``tir fal``: a fal of Hafez, one of his ghazals chosen at random by ganjoor.net.

The two hemistichs of each couplet are set side by side, the first on the right, as in a book.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from . import __url__, __version__
from .persian import width as text_width
from .style import Painter

URL = "https://api.ganjoor.net/api/ganjoor/hafez/faal"
SITE = "https://ganjoor.net"
TITLE = "\u0641\u0627\u0644 \u062d\u0627\u0641\u0638"  # Fal-e Hafez
GAP = 6


class FalError(Exception):
    """No fal could be read."""


@dataclass(frozen=True)
class Ghazal:
    title: str  # e.g. "Ghazal 274", in Persian
    couplets: list[tuple[str, str]]
    url: str


def parse(data: dict[str, Any]) -> Ghazal:
    """A ghazal from the answer of ganjoor.net."""
    hemistichs: dict[int, list[str]] = {}
    for verse in sorted(data.get("verses") or [], key=lambda verse: verse.get("vOrder") or 0):
        index, text = verse.get("coupletIndex"), str(verse.get("text") or "").strip()
        if isinstance(index, int) and text:
            hemistichs.setdefault(index, []).append(text)
    couplets = [(parts[0], " ".join(parts[1:])) for _, parts in sorted(hemistichs.items())]
    if not couplets:
        raise FalError("the answer of ganjoor.net has no verses")
    return Ghazal(str(data.get("title") or "").strip(), couplets, SITE + str(data.get("fullUrl") or "/hafez"))


def fetch(timeout: float = 15) -> Ghazal:
    request = urllib.request.Request(
        URL, headers={"User-Agent": f"tir/{__version__} (+{__url__})", "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise FalError(f"ganjoor.net is not reachable ({error})") from error
    if not isinstance(data, dict):
        raise FalError("ganjoor.net answered something unexpected")
    return parse(data)


def _center(text: str, width: int) -> str:
    left = (width - text_width(text)) // 2
    return " " * left + text + " " * (width - text_width(text) - left)


def view(ghazal: Ghazal, paint: Painter, width: int = 80) -> list[str]:
    """The ghazal, couplet by couplet; one hemistich a line when the terminal is narrow."""
    visual = paint.persian == "visual"
    pairs = [(paint.fa(first), paint.fa(second)) for first, second in ghazal.couplets]
    column = max(text_width(part) for pair in pairs for part in pair)
    title = paint.fa(f"{TITLE} \u00b7 {ghazal.title}" if ghazal.title else TITLE)
    side_by_side = 2 * column + GAP + 4 <= width
    total = 2 * column + GAP if side_by_side else column
    lines = [paint(_center(title, total).rstrip(), "accent"), ""]
    for first, second in pairs:
        if side_by_side:
            # A terminal that writes right to left puts the first hemistich on the right itself.
            left, right = (second, first) if visual else (first, second)
            lines.append(paint(_center(left, column), "normal") + " " * GAP + paint(_center(right, column), "normal"))
        else:
            for part in (first, second):
                pad = total - text_width(part) if visual else 0
                lines.append(" " * pad + paint(part, "normal"))
            lines.append("")
    if lines[-1]:
        lines.append("")
    lines.append(paint("From ganjoor.net: ", "note") + paint(ghazal.url, "link"))
    return [line.rstrip() for line in lines]
