"""Prayer times (Oghat-e Shar'i) of Iranian cities, computed locally.

The method is the one of the Institute of Geophysics of the University of Tehran: Fajr when
the sun is 17.7 degrees below the horizon, Maghrib at 4.5 degrees, and the Islamic midnight
halfway between sunset and Fajr. Sunrise and sunset use 0.833 degrees (refraction and the
radius of the sun). The position of the sun comes from the approximate solar coordinates of
the U.S. Naval Observatory, and the times are found as described on PrayTimes.org.

Computed times can differ by about a minute from official timetables; for Tehran, tir shows
the official times of time.ir when it can.
"""

from __future__ import annotations

import datetime
import math
import os
from dataclasses import dataclass

PRAYERS: tuple[tuple[str, str, str], ...] = (
    ("fajr", "Azan-e Sobh", "اذان صبح"),
    ("sunrise", "Tolu'-e Aftab", "طلوع آفتاب"),
    ("dhuhr", "Azan-e Zohr", "اذان ظهر"),
    ("sunset", "Ghorub-e Aftab", "غروب آفتاب"),
    ("maghrib", "Azan-e Maghreb", "اذان مغرب"),
    ("midnight", "Nime-shab-e Shar'i", "نیمه‌شب شرعی"),
)

FAJR_ANGLE = 17.7
MAGHRIB_ANGLE = 4.5
SUNRISE_ANGLE = 0.833
IRAN_UTC_OFFSET = 3.5
AZANS = ("fajr", "dhuhr", "maghrib")  # the times of the call to prayer
DEFAULT_CITY = "tehran"
_END_OF_DAYLIGHT_SAVING = datetime.date(2022, 9, 22)


@dataclass(frozen=True)
class City:
    key: str
    name: str
    name_fa: str
    latitude: float
    longitude: float
    aliases: tuple[str, ...] = ()


# The capitals of the 31 provinces, then other cities (coordinates from GeoNames).
CITIES: tuple[City, ...] = (
    City("tehran", "Tehran", "تهران", 35.6944, 51.4215),
    City("karaj", "Karaj", "کرج", 35.8327, 50.9916),
    City("isfahan", "Isfahan", "اصفهان", 32.6525, 51.6746, ("esfahan",)),
    City("shiraz", "Shiraz", "شیراز", 29.6103, 52.5311),
    City("mashhad", "Mashhad", "مشهد", 36.2981, 59.6057),
    City("tabriz", "Tabriz", "تبریز", 38.0800, 46.2919),
    City("urmia", "Urmia", "ارومیه", 37.5527, 45.0761, ("orumiyeh", "urumieh")),
    City("ahvaz", "Ahvaz", "اهواز", 31.3190, 48.6842, ("ahwaz",)),
    City("qom", "Qom", "قم", 34.6401, 50.8764, ("ghom",)),
    City("kermanshah", "Kermanshah", "کرمانشاه", 34.3142, 47.0650),
    City("rasht", "Rasht", "رشت", 37.2761, 49.5886),
    City("zahedan", "Zahedan", "زاهدان", 29.4963, 60.8629),
    City("kerman", "Kerman", "کرمان", 30.2832, 57.0788),
    City("hamadan", "Hamadan", "همدان", 34.7992, 48.5146, ("hamedan",)),
    City("yazd", "Yazd", "یزد", 31.8972, 54.3675),
    City("ardabil", "Ardabil", "اردبیل", 38.2498, 48.2933),
    City("bandar-abbas", "Bandar Abbas", "بندرعباس", 27.1865, 56.2808),
    City("arak", "Arak", "اراک", 34.0949, 49.6981),
    City("zanjan", "Zanjan", "زنجان", 36.6764, 48.4963),
    City("sanandaj", "Sanandaj", "سنندج", 35.3150, 46.9988),
    City("qazvin", "Qazvin", "قزوین", 36.2688, 50.0041, ("ghazvin",)),
    City("khorramabad", "Khorramabad", "خرم‌آباد", 33.4878, 48.3558, ("khoramabad",)),
    City("gorgan", "Gorgan", "گرگان", 36.8427, 54.4439),
    City("sari", "Sari", "ساری", 36.5633, 53.0601),
    City("bojnurd", "Bojnurd", "بجنورد", 37.4747, 57.3290, ("bojnord",)),
    City("birjand", "Birjand", "بیرجند", 32.8663, 59.2211),
    City("ilam", "Ilam", "ایلام", 33.6374, 46.4227),
    City("bushehr", "Bushehr", "بوشهر", 28.9689, 50.8366),
    City("shahrekord", "Shahrekord", "شهرکرد", 32.3256, 50.8644, ("shahr-e kord",)),
    City("yasuj", "Yasuj", "یاسوج", 30.6667, 51.5833, ("yasouj",)),
    City("semnan", "Semnan", "سمنان", 35.5833, 53.3833),
    City("gonabad", "Gonabad", "گناباد", 34.3529, 58.6837, ("gunabad",)),
)


@dataclass(frozen=True)
class PrayerTimes:
    place: str
    date: datetime.date
    times: dict[str, str]  # "fajr" -> "05:43", ...
    source: str  # "time.ir" or "computed"


def _simplify(text: str) -> str:
    return "".join(character for character in text.lower() if character not in " -_'\u200c")


def find_city(text: str) -> City:
    """Finds a city by its English or Persian name; a unique beginning is enough."""
    wanted = _simplify(text)
    if not wanted:
        raise LookupError("empty city name")
    for city in CITIES:
        names = (city.key, city.name, city.name_fa, *city.aliases)
        if wanted in {_simplify(name) for name in names}:
            return city
    matches = [
        city
        for city in CITIES
        if any(_simplify(name).startswith(wanted) for name in (city.key, city.name, city.name_fa, *city.aliases))
    ]
    if len(matches) == 1:
        return matches[0]
    if matches:
        raise LookupError("{!r} could be {}".format(text, ", ".join(city.name for city in matches)))
    raise LookupError(f"unknown city {text!r}; `tir azan --list` shows the cities")


def default_city() -> City:
    """The city in the TIR_CITY environment variable, else the one of `tir config city`, else Tehran."""
    from . import config

    return find_city(os.environ.get("TIR_CITY") or config.get("city"))


def label(key: str, persian: bool = False) -> str:
    """The name of a prayer time, e.g. "Azan-e Zohr" or "اذان ظهر"."""
    for name, english, farsi in PRAYERS:
        if name == key:
            return farsi if persian else english
    raise KeyError(key)


def utc_offset(date: datetime.date) -> float:
    """Iran's UTC offset in hours on a date.

    Daylight saving time ended in Iran on 22 September 2022; earlier dates use the time
    zone database of the system when there is one.
    """
    if date >= _END_OF_DAYLIGHT_SAVING:
        return IRAN_UTC_OFFSET
    try:
        from zoneinfo import ZoneInfo

        offset = datetime.datetime(date.year, date.month, date.day, 12, tzinfo=ZoneInfo("Asia/Tehran")).utcoffset()
        if offset is not None:
            return offset.total_seconds() / 3600
    except Exception:  # no time zone database, e.g. on Windows without the tzdata package
        pass
    return IRAN_UTC_OFFSET


def _sin(degrees: float) -> float:
    return math.sin(math.radians(degrees))


def _cos(degrees: float) -> float:
    return math.cos(math.radians(degrees))


def _fix(value: float, modulus: float) -> float:
    return value - modulus * math.floor(value / modulus)


def _julian_day(date: datetime.date) -> float:
    year, month = date.year, date.month
    if month <= 2:
        year -= 1
        month += 12
    century = year // 100
    return (
        math.floor(365.25 * (year + 4716))
        + math.floor(30.6001 * (month + 1))
        + date.day
        + 2
        - century
        + century // 4
        - 1524.5
    )


def _sun_position(julian_day: float) -> tuple[float, float]:
    """The declination of the sun (degrees) and the equation of time (hours)."""
    days = julian_day - 2451545.0
    anomaly = _fix(357.529 + 0.98560028 * days, 360)
    mean_longitude = _fix(280.459 + 0.98564736 * days, 360)
    longitude = _fix(mean_longitude + 1.915 * _sin(anomaly) + 0.020 * _sin(2 * anomaly), 360)
    obliquity = 23.439 - 0.00000036 * days
    right_ascension = math.degrees(math.atan2(_cos(obliquity) * _sin(longitude), _cos(longitude))) / 15
    equation = mean_longitude / 15 - _fix(right_ascension, 24)
    declination = math.degrees(math.asin(_sin(obliquity) * _sin(longitude)))
    return declination, equation


def compute_hours(
    date: datetime.date, latitude: float, longitude: float, offset: float | None = None
) -> dict[str, float]:
    """Prayer times as hours after local midnight (the midnight can be after 24)."""
    offset = utc_offset(date) if offset is None else offset
    base = _julian_day(date) - longitude / (15 * 24)

    def noon(guess: float) -> float:
        return _fix(12 - _sun_position(base + guess / 24)[1], 24)

    def sun_angle_time(angle: float, guess: float, before_noon: bool) -> float:
        declination = _sun_position(base + guess / 24)[0]
        cosine = (-_sin(angle) - _sin(declination) * _sin(latitude)) / (_cos(declination) * _cos(latitude))
        hours = math.degrees(math.acos(max(-1.0, min(1.0, cosine)))) / 15
        return noon(guess) - hours if before_noon else noon(guess) + hours

    times = {
        "fajr": sun_angle_time(FAJR_ANGLE, 5, True),
        "sunrise": sun_angle_time(SUNRISE_ANGLE, 6, True),
        "dhuhr": noon(12),
        "sunset": sun_angle_time(SUNRISE_ANGLE, 18, False),
        "maghrib": sun_angle_time(MAGHRIB_ANGLE, 18, False),
    }
    shift = offset - longitude / 15
    times = {name: value + shift for name, value in times.items()}
    times["midnight"] = times["sunset"] + _fix(times["fajr"] - times["sunset"], 24) / 2
    return times


def clock(hours: float) -> str:
    """Hours after midnight as HH:MM, rounded to the minute."""
    minutes = math.floor(_fix(hours, 24) * 60 + 0.5) % (24 * 60)
    return "{:02d}:{:02d}".format(*divmod(minutes, 60))


def compute(city: City, date: datetime.date) -> PrayerTimes:
    hours = compute_hours(date, city.latitude, city.longitude)
    return PrayerTimes(
        place=city.name,
        date=date,
        times={name: clock(hours[name]) for name, _, _ in PRAYERS},
        source="computed",
    )


def moments(times: PrayerTimes) -> list[tuple[str, datetime.datetime]]:
    """The prayer times as datetimes, in order; the midnight may fall on the next day."""
    result = []
    previous: datetime.datetime | None = None
    for name, _, _ in PRAYERS:
        hour, minute = (int(part) for part in times.times[name].split(":"))
        moment = datetime.datetime.combine(times.date, datetime.time(hour, minute))
        if previous is not None and moment < previous:
            moment += datetime.timedelta(days=1)
        result.append((name, moment))
        previous = moment
    return result


def next_prayer(
    times: PrayerTimes, now: datetime.datetime, only: tuple[str, ...] | None = None
) -> tuple[str, datetime.datetime] | None:
    """The first of the times (or of the ``only`` ones) after ``now``, or None."""
    for name, moment in moments(times):
        if moment > now and (only is None or name in only):
            return name, moment
    return None


def next_azan(city: City, now: datetime.datetime, today: PrayerTimes | None = None) -> tuple[str, datetime.datetime]:
    """The next call to prayer in a city, tomorrow's Fajr when today's are over.

    ``today`` can give the times of today, e.g. the official ones of time.ir.
    """
    times = today if today is not None and today.date == now.date() else compute(city, now.date())
    found = next_prayer(times, now, AZANS)
    if found is not None:
        return found
    tomorrow = compute(city, now.date() + datetime.timedelta(days=1))
    return next(item for item in moments(tomorrow) if item[0] == "fajr")
