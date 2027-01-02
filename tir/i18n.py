"""Persian output (``tir config language fa``): numbers and countdowns in Persian.

Nothing is imported here, so that the quick greeting of a new terminal can use it. The names of
the months and of the week days are in ``tir.model``.
"""

from __future__ import annotations

TYPE_CHECKING = False
if TYPE_CHECKING:
    import datetime

LANGUAGES = ("en", "fa")
_DIGITS = str.maketrans("0123456789", "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9")
AND = " و "  # " va ", between the parts of a duration


def digits(text: str) -> str:
    """Writes the digits 0-9 of a text as Persian digits."""
    return text.translate(_DIGITS)


def duration(delta: datetime.timedelta, seconds: bool = False) -> str:
    """e.g. "۴ ساعت و ۴۰ دقیقه", or with the seconds "۴ ساعت و ۴۰ دقیقه و ۱۲ ثانیه"."""
    total = max(0, int(delta.total_seconds()))
    hours, rest = divmod(total, 3600)
    minutes, rest = divmod(rest, 60)
    parts = [f"{hours} ساعت"] if hours else []
    if minutes or not hours:
        parts.append(f"{minutes} دقیقه")
    if seconds:
        parts.append(f"{rest} ثانیه")
    return digits(AND.join(parts))


def days_duration(delta: datetime.timedelta) -> str:
    """e.g. "۱۲ روز و ۳ ساعت", or "۳ ساعت و ۲۰ دقیقه" within a day."""
    minutes = max(0, int(delta.total_seconds()) // 60)
    days, minutes = divmod(minutes, 24 * 60)
    hours, minutes = divmod(minutes, 60)
    if days:
        parts = [f"{days} روز"] + ([f"{hours} ساعت"] if hours else [])
    else:
        parts = ([f"{hours} ساعت"] if hours else []) + ([f"{minutes} دقیقه"] if minutes or not hours else [])
    return digits(AND.join(parts))


def relative_days(days: int) -> str:
    """e.g. "امروز", "فردا", "۴ روز دیگر" or "۳ روز پیش"."""
    if days == 0:
        return "امروز"
    if days == 1:
        return "فردا"
    if days == 2:
        return "پس\u200cفردا"
    if days == -1:
        return "دیروز"
    if days > 0:
        return digits(f"{days} روز دیگر")
    return digits(f"{-days} روز پیش")


def later(text: str) -> str:
    """A countdown: "۴ ساعت و ۴۰ دقیقه دیگر"."""
    return text + " دیگر"
