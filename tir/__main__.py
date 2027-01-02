"""The entry point of tir: the ``tir`` command and ``python -m tir``.

A plain "tir greet" takes the quick path, which loads almost nothing, when today's facts are
saved; everything else goes to the full program.
"""

from __future__ import annotations

import sys


def main() -> int:
    arguments = sys.argv[1:]
    if arguments[:1] == ["greet"]:
        from .quick import main as greet

        status = greet(arguments[1:])
        if status is not None:
            return status
    elif arguments[:1] == ["prompt"]:
        from .quick import prompt

        status = prompt(arguments[1:])
        if status is not None:
            return status
    from .cli import main as run

    return run()


if __name__ == "__main__":
    raise SystemExit(main())
