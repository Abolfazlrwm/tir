"""The moment of Nowruz (Tahvil-e Sal): the March equinox, computed locally.

The equinox is found with the method of Jean Meeus (Astronomical Algorithms, 2nd edition,
chapter 27): a mean instant corrected by 24 periodic terms. Terrestrial time is turned into
universal time with the Delta T polynomials of Espenak and Meeus. For the Nowruz of 1399 to
1409 the results are within 40 seconds of the moments announced by the University of
Tehran, so tir shows them to the minute.

A Jalali year begins on the day of the equinox when the equinox happens before noon in
Tehran (12:00 Iran Standard Time), and on the next day otherwise. With the equinoxes
computed here, this rule gives the same Nowruz as the calendar of tir for every year from
1210 to 1633.
"""

from __future__ import annotations

import datetime
import math

from . import jalali

IRAN_STANDARD_TIME = datetime.timedelta(hours=3, minutes=30)
_J2000 = 2451545.0
_EPOCH = datetime.datetime(2000, 1, 1, 12)  # Julian day 2451545.0

# Table 27.C of Meeus: amplitude (1e-5 day), phase (degrees), rate (degrees per century).
_TERMS = (
    (485, 324.96, 1934.136),
    (203, 337.23, 32964.467),
    (199, 342.08, 20.186),
    (182, 27.85, 445267.112),
    (156, 73.14, 45036.886),
    (136, 171.52, 22518.443),
    (77, 222.54, 65928.934),
    (74, 296.72, 3034.906),
    (70, 243.58, 9037.513),
    (58, 119.81, 33718.147),
    (52, 297.17, 150.678),
    (50, 21.02, 2281.226),
    (45, 247.54, 29929.562),
    (44, 325.15, 31555.956),
    (29, 60.93, 4443.417),
    (18, 155.12, 67555.328),
    (17, 288.79, 4562.452),
    (16, 198.04, 62894.029),
    (14, 199.76, 31436.921),
    (12, 95.39, 14577.848),
    (12, 287.11, 31931.756),
    (12, 320.81, 34777.259),
    (9, 227.73, 1222.114),
    (8, 15.45, 16859.074),
)


def delta_t(year: float) -> float:
    """Terrestrial time minus universal time, in seconds (about 69 s in the 2020s)."""
    if year < 1860:
        t = year - 1800
        return (
            13.72
            - 0.332447 * t
            + 0.0068612 * t**2
            + 0.0041116 * t**3
            - 0.00037436 * t**4
            + 0.0000121272 * t**5
            - 0.0000001699 * t**6
            + 0.000000000875 * t**7
        )
    if year < 1900:
        t = year - 1860
        return 7.62 + 0.5737 * t - 0.251754 * t**2 + 0.01680668 * t**3 - 0.0004473624 * t**4 + t**5 / 233174
    if year < 1920:
        t = year - 1900
        return -2.79 + 1.494119 * t - 0.0598939 * t**2 + 0.0061966 * t**3 - 0.000197 * t**4
    if year < 1941:
        t = year - 1920
        return 21.20 + 0.84493 * t - 0.076100 * t**2 + 0.0020936 * t**3
    if year < 1961:
        t = year - 1950
        return 29.07 + 0.407 * t - t**2 / 233 + t**3 / 2547
    if year < 1986:
        t = year - 1975
        return 45.45 + 1.067 * t - t**2 / 260 - t**3 / 718
    if year < 2005:
        t = year - 2000
        return 63.86 + 0.3345 * t - 0.060374 * t**2 + 0.0017275 * t**3 + 0.000651814 * t**4 + 0.00002373599 * t**5
    if year < 2015:
        t = year - 2000
        return 62.92 + 0.32217 * t + 0.005589 * t**2
    if year < 2050:  # measured: about 69.2 s since 2017; slowly growing afterwards
        return 69.2 + 0.2 * (year - 2025)
    u = (year - 1820) / 100
    return -20 + 32 * u**2


def march_equinox(year: int) -> datetime.datetime:
    """The March equinox of a Gregorian year, in universal time (a naive datetime)."""
    y = (year - 2000) / 1000
    mean = 2451623.80984 + 365242.37404 * y + 0.05169 * y**2 - 0.00411 * y**3 - 0.00057 * y**4
    t = (mean - _J2000) / 36525
    w = math.radians(35999.373 * t - 2.47)
    delta_lambda = 1 + 0.0334 * math.cos(w) + 0.0007 * math.cos(2 * w)
    terms = sum(amplitude * math.cos(math.radians(phase + rate * t)) for amplitude, phase, rate in _TERMS)
    julian_day = mean + 0.00001 * terms / delta_lambda
    terrestrial = _EPOCH + datetime.timedelta(days=julian_day - _J2000)
    return terrestrial - datetime.timedelta(seconds=delta_t(year + 0.2))


def tahvil(jalali_year: int) -> datetime.datetime:
    """The moment the Jalali year begins (Tahvil-e Sal), in Iran Standard Time (naive)."""
    if not jalali.MIN_YEAR <= jalali_year <= jalali.MAX_YEAR:
        raise ValueError(f"the year must be between {jalali.MIN_YEAR} and {jalali.MAX_YEAR}")
    return march_equinox(jalali_year + 621) + IRAN_STANDARD_TIME


def next_tahvil(now: datetime.datetime) -> tuple[int, datetime.datetime] | None:
    """The next Tahvil-e Sal after ``now`` (Iran time) as (Jalali year, moment), or None.

    The Tahvil can come shortly after midnight of 1 Farvardin, so this year's is checked too.
    """
    try:
        year = jalali.from_gregorian(now.date())[0]
    except ValueError:  # after the calendar of tir
        return None
    while year <= jalali.MAX_YEAR:
        moment = tahvil(year)
        if moment > now:
            return year, moment
        year += 1
    return None


def coming_nowruz(today: datetime.date) -> tuple[int, int] | None:
    """The Jalali year of today's or the coming Nowruz, and the days until its 1 Farvardin.

    On 1 Farvardin this is the year that began; after the Tahvil on 29 or 30 Esfand it is the
    year that is beginning.
    """
    try:
        current = jalali.from_gregorian(today)[0]
    except ValueError:
        return None
    for year in (current, current + 1):
        if year > jalali.MAX_YEAR:
            return None
        days = (jalali.nowruz(year) - today).days
        if days >= 0:
            return year, days
    return None


def to_minute(moment: datetime.datetime) -> datetime.datetime:
    """Rounds a moment to the nearest minute."""
    return (moment + datetime.timedelta(seconds=30)).replace(second=0, microsecond=0)


# The moon

SYNODIC_MONTH = 29.530588853  # days from one new moon to the next, on average
_NEW_MOON = datetime.datetime(2000, 1, 6, 18, 14)  # a new moon, in universal time
MOON_PHASES = (
    "New moon",
    "Waxing crescent",
    "First quarter",
    "Waxing gibbous",
    "Full moon",
    "Waning gibbous",
    "Last quarter",
    "Waning crescent",
)


def moon(moment: datetime.datetime) -> tuple[str, float, float]:
    """The moon at a moment of Iran time: (its phase, the lit fraction, its age in days).

    The mean motion of the moon is used, which is within about half a day of the true phases.
    """
    universal = moment - IRAN_STANDARD_TIME
    age = ((universal - _NEW_MOON).total_seconds() / 86400) % SYNODIC_MONTH
    lit = (1 - math.cos(2 * math.pi * age / SYNODIC_MONTH)) / 2
    return MOON_PHASES[int(age / SYNODIC_MONTH * 8 + 0.5) % 8], lit, age
