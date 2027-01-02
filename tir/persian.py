"""Persian text in terminals that cannot write right to left.

Most terminals of Windows, the terminal of VS Code and many others draw every line from left to
right and do not join Arabic letters, so Persian text comes out backwards and in pieces. For
them tir writes Persian in visual order, with the joined forms of its letters (the Arabic
presentation forms of Unicode), the way a right-to-left terminal would draw it. Terminals that
handle right-to-left text themselves (GNOME Terminal and the other VTE terminals, Konsole,
Terminal of macOS) get the text as it is. ``tir config persian`` chooses: auto, visual or logical.
"""

from __future__ import annotations

import os
import unicodedata

MODES = ("auto", "visual", "logical")
ZWNJ = "\u200c"
ZWJ = "\u200d"
_MIRRORED = str.maketrans("()[]{}<>«»", ")(][}{><»«")
_ALEFS = {
    "\u0627": "ARABIC LIGATURE LAM WITH ALEF",
    "\u0622": "ARABIC LIGATURE LAM WITH ALEF WITH MADDA ABOVE",
    "\u0623": "ARABIC LIGATURE LAM WITH ALEF WITH HAMZA ABOVE",
    "\u0625": "ARABIC LIGATURE LAM WITH ALEF WITH HAMZA BELOW",
}
_LAM = "\u0644"
_forms: dict[str, tuple[str, str, str, str]] = {}


def _lookup(name: str) -> str:
    try:
        return unicodedata.lookup(name)
    except KeyError:
        return ""


def forms(letter: str) -> tuple[str, str, str, str] | None:
    """The isolated, final, initial and medial forms of an Arabic letter ("" when it has none)."""
    if letter not in _forms:
        name = unicodedata.name(letter, "")
        found = ("", "", "", "")
        if name.startswith("ARABIC LETTER "):
            found = (
                _lookup(name + " ISOLATED FORM"),
                _lookup(name + " FINAL FORM"),
                _lookup(name + " INITIAL FORM"),
                _lookup(name + " MEDIAL FORM"),
            )
        _forms[letter] = found
    result = _forms[letter]
    return result if result[0] else None


def is_persian(character: str) -> bool:
    """A letter or mark of the Arabic script."""
    return "\u0600" <= character <= "\u06ff" or "\ufb50" <= character <= "\ufeff" or character in (ZWNJ, ZWJ)


def has_persian(text: str) -> bool:
    return any("\u0600" <= character <= "\u06ff" for character in text)


def _is_mark(character: str) -> bool:
    return bool(unicodedata.combining(character)) or character == "\u0670"


def shape(text: str) -> str:
    """Joins the letters: each one takes its isolated, final, initial or medial form."""
    characters = list(text)
    result: list[str] = []
    joins_previous = False  # the letter before can join the next one
    index = 0
    while index < len(characters):
        character = characters[index]
        if _is_mark(character):
            result.append(character)
            index += 1
            continue
        found = forms(character)
        if found is None:
            joins_previous = False
            if character not in (ZWNJ, ZWJ):
                result.append(character)
            index += 1
            continue
        following = index + 1
        while following < len(characters) and _is_mark(characters[following]):
            following += 1
        after = characters[following] if following < len(characters) else ""
        if character == _LAM and after in _ALEFS:  # lam and alef make one letter
            ligature = _ALEFS[after]
            result.append(_lookup(ligature + (" FINAL FORM" if joins_previous else " ISOLATED FORM")))
            result.extend(characters[index + 1 : following])
            joins_previous = False
            index = following + 1
            continue
        next_forms = forms(after) if after else None
        joins_next = bool(found[2]) and next_forms is not None and bool(next_forms[1])
        joins_back = joins_previous and bool(found[1])  # hamza has no final form: it never joins
        if joins_back and joins_next:
            form = found[3]
        elif joins_back:
            form = found[1]
        elif joins_next:
            form = found[2]
        else:
            form = found[0]
        result.append(form)
        joins_previous = bool(found[2])
        index += 1
    return "".join(result)


def _direction(character: str) -> str:
    if character.isdigit():
        return "N"
    if is_persian(character) or _is_mark(character):
        return "R"
    if character.isalpha():
        return "L"
    return " "


def visual(text: str, marks: bool = False) -> str:
    """A right-to-left line in the order in which a left-to-right terminal draws it.

    Persian words are joined and reversed; numbers and Latin words keep their order; the pieces
    are laid out from right to left. ``marks`` keeps the short vowels, which many terminals draw badly.
    """
    shaped = shape(text)
    if not marks:
        shaped = "".join(character for character in shaped if not _is_mark(character))
    runs: list[list[str]] = []  # [direction, text]
    for position, character in enumerate(shaped):
        direction = _direction(character)
        if direction == " " and character in "/:.,-" and runs and runs[-1][0] == "N":
            after = shaped[position + 1] if position + 1 < len(shaped) else ""
            if after.isdigit():  # 1405/10/12, 05:14, 3.5
                direction = "N"
        if runs and runs[-1][0] == direction:
            runs[-1][1] += character
        else:
            runs.append([direction, character])
    # Spaces and signs between two Latin pieces stay with them; elsewhere they go right to left
    # (as in the Unicode bidirectional algorithm, numbers count as right to left for them).
    for index, run in enumerate(runs):
        if run[0] == " ":
            before = runs[index - 1][0] if index else "R"
            after = runs[index + 1][0] if index + 1 < len(runs) else "R"
            run[0] = "L" if before == "L" and after == "L" else "R"
    merged: list[list[str]] = []  # neighbours of the same direction go together, in their order
    for direction, piece in runs:
        if merged and merged[-1][0] == direction:
            merged[-1][1] += piece
        else:
            merged.append([direction, piece])
    pieces = []
    for direction, piece in reversed(merged):
        if direction == "R":
            clusters: list[str] = []
            for character in piece:
                if clusters and _is_mark(character):
                    clusters[-1] += character
                else:
                    clusters.append(character)
            pieces.append("".join(reversed(clusters)).translate(_MIRRORED))
        else:
            pieces.append(piece)
    return "".join(pieces)


def width(text: str) -> int:
    """The number of terminal cells of a text without wide characters."""
    return sum(0 if _is_mark(character) or character in (ZWNJ, ZWJ) else 1 for character in text)


def terminal_mode(setting: str = "auto") -> str:
    """ "visual" or "logical": how this terminal wants Persian text."""
    setting = (os.environ.get("TIR_PERSIAN") or setting).strip().lower()
    if setting in ("visual", "logical"):
        return setting
    if os.environ.get("VTE_VERSION") or os.environ.get("KONSOLE_VERSION"):
        return "logical"
    if os.environ.get("TERM_PROGRAM") == "Apple_Terminal":
        return "logical"
    return "visual"


def display(text: str, mode: str) -> str:
    """The text for a terminal of this mode; unchanged without Persian letters."""
    if mode != "visual" or not has_persian(text):
        return text
    return visual(text)
