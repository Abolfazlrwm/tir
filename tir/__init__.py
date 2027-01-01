"""tir: Iran's calendar in your terminal, powered by https://www.time.ir.

Besides the ``tir`` command, the package can be used from Python::

    >>> import datetime, tir
    >>> tir.from_gregorian(datetime.date(2026, 12, 31))
    (1405, 10, 10)
    >>> tir.to_gregorian(1405, 1, 1)
    datetime.date(2026, 3, 21)
"""

__version__ = "27.01.01.1"
__description__ = (
    "Iran's calendar in your terminal: Jalali, Gregorian and Hijri dates, holidays, "
    "date conversion and prayer times, powered by time.ir"
)
__url__ = "https://github.com/Abolfazlrwm/tir"
__issues_url__ = __url__ + "/issues"
__original_url__ = "https://github.com/pouriya/tir"

from .jalali import from_gregorian, is_leap, month_length, nowruz, to_gregorian

__all__ = [
    "__description__",
    "__url__",
    "__version__",
    "from_gregorian",
    "is_leap",
    "month_length",
    "nowruz",
    "to_gregorian",
]
