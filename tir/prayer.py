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
import re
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


# The capitals of the 31 provinces (coordinates from GeoNames), then other cities. Any other place:
# NAME@LATITUDE,LONGITUDE (see find_city).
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
    # More cities, with the coordinates of Wikidata
    City("neyshabur", "Neyshabur", "نیشابور", 36.2133, 58.7958, ("nishapur",)),
    City("sabzevar", "Sabzevar", "سبزوار", 36.2125, 57.6819),
    City("torbat-e-heydarieh", "Torbat-e Heydarieh", "تربت حیدریه", 35.2739, 59.2194, ("torbat heydarieh",)),
    City("kashmar", "Kashmar", "کاشمر", 35.2383, 58.4656),
    City("quchan", "Quchan", "قوچان", 37.1061, 58.5094, ("ghuchan",)),
    City("torbat-e-jam", "Torbat-e Jam", "تربت جام", 35.2439, 60.6225),
    City("taybad", "Taybad", "تایباد", 34.7400, 60.7756),
    City("chenaran", "Chenaran", "چناران", 36.6456, 59.1211),
    City("bardaskan", "Bardaskan", "بردسکن", 35.2631, 57.9722),
    City("bajestan", "Bajestan", "بجستان", 34.5164, 58.1844),
    City("khaf", "Khaf", "خواف", 34.5764, 60.1408, ("khvaf",)),
    City("fariman", "Fariman", "فریمان", 35.7069, 59.8500),
    City("sarakhs", "Sarakhs", "سرخس", 36.5450, 61.1578),
    City("dargaz", "Dargaz", "درگز", 37.4444, 59.1081),
    City("ferdows", "Ferdows", "فردوس", 34.0186, 58.1722, ("ferdos",)),
    City(
        "qaen",
        "Qaen",
        "قائن",
        33.7256,
        59.1897,
        (
            "ghaen",
            "qayen",
        ),
    ),
    City("tabas", "Tabas", "طبس", 33.5958, 56.9244),
    City("nehbandan", "Nehbandan", "نهبندان", 31.5419, 60.0364),
    City("shirvan", "Shirvan", "شیروان", 37.3967, 57.9294),
    City("esfarayen", "Esfarayen", "اسفراین", 37.0764, 57.5100),
    City("kashan", "Kashan", "کاشان", 33.9881, 51.4425),
    City("khomeyni-shahr", "Khomeyni Shahr", "خمینی\u200cشهر", 32.6856, 51.5361),
    City("najafabad", "Najafabad", "نجف\u200cآباد", 32.6347, 51.3653),
    City("shahin-shahr", "Shahin Shahr", "شاهین\u200cشهر", 32.8578, 51.5528),
    City("shahreza", "Shahreza", "شهرضا", 32.0089, 51.8642),
    City("aran-va-bidgol", "Aran va Bidgol", "آران و بیدگل", 34.0575, 51.4828),
    City("golpayegan", "Golpayegan", "گلپایگان", 33.4536, 50.2883),
    City("mobarakeh", "Mobarakeh", "مبارکه", 32.3464, 51.5044),
    City("nain", "Nain", "نائین", 32.8600, 53.0875, ("naein",)),
    City("natanz", "Natanz", "نطنز", 33.5111, 51.9181),
    City("marvdasht", "Marvdasht", "مرودشت", 29.8763, 52.8063),
    City("jahrom", "Jahrom", "جهرم", 28.5014, 53.5696),
    City("fasa", "Fasa", "فسا", 28.9360, 53.6505),
    City("kazerun", "Kazerun", "کازرون", 29.6167, 51.6500),
    City("darab", "Darab", "داراب", 28.7532, 54.5481),
    City("lar", "Lar", "لار", 27.6833, 54.3417),
    City("firuzabad", "Firuzabad", "فیروزآباد", 28.8436, 52.5706),
    City("abadeh", "Abadeh", "آباده", 31.1608, 52.6506),
    City("neyriz", "Neyriz", "نی\u200cریز", 29.1989, 54.3278),
    City("dezful", "Dezful", "دزفول", 32.3811, 48.4058),
    City("abadan", "Abadan", "آبادان", 30.3392, 48.3042),
    City("andimeshk", "Andimeshk", "اندیمشک", 32.4719, 48.3467),
    City("mahshahr", "Bandar Mahshahr", "بندر ماهشهر", 30.5567, 49.1886, ("bandar-mahshahr",)),
    City("khorramshahr", "Khorramshahr", "خرمشهر", 30.4408, 48.1842),
    City("behbahan", "Behbahan", "بهبهان", 30.5958, 50.2417),
    City("izeh", "Izeh", "ایذه", 31.8314, 49.8694),
    City("shushtar", "Shushtar", "شوشتر", 32.0497, 48.8483),
    City("masjed-soleyman", "Masjed Soleyman", "مسجدسلیمان", 31.9580, 49.2902),
    City("shush", "Shush", "شوش", 32.1942, 48.2436),
    City("ramhormoz", "Ramhormoz", "رامهرمز", 31.2800, 49.6036),
    City("omidiyeh", "Omidiyeh", "امیدیه", 30.7597, 49.7050),
    City("susangerd", "Susangerd", "سوسنگرد", 31.5608, 48.1831),
    City("maragheh", "Maragheh", "مراغه", 37.3919, 46.2392),
    City("marand", "Marand", "مرند", 38.4328, 45.7750),
    City("mianeh", "Mianeh", "میانه", 37.4284, 47.7058, ("miyaneh",)),
    City("ahar", "Ahar", "اهر", 38.4775, 47.0662),
    City("bonab", "Bonab", "بناب", 37.3403, 46.0561),
    City("khoy", "Khoy", "خوی", 38.5517, 44.9595),
    City("bukan", "Bukan", "بوکان", 36.5211, 46.2089),
    City("mahabad", "Mahabad", "مهاباد", 36.7650, 45.7210),
    City("miandoab", "Miandoab", "میاندوآب", 36.9667, 46.1096),
    City("salmas", "Salmas", "سلماس", 38.2000, 44.7667),
    City("piranshahr", "Piranshahr", "پیرانشهر", 36.6944, 45.1417),
    City("naqadeh", "Naqadeh", "نقده", 36.9553, 45.3881),
    City("maku", "Maku", "ماکو", 39.2906, 44.4583),
    City("sardasht", "Sardasht", "سردشت", 36.1553, 45.4789),
    City("takab", "Takab", "تکاب", 36.4008, 47.1131),
    City("saqqez", "Saqqez", "سقز", 36.2500, 46.2736, ("saqez",)),
    City("marivan", "Marivan", "مریوان", 35.5269, 46.1761),
    City("baneh", "Baneh", "بانه", 35.9975, 45.8853),
    City("qorveh", "Qorveh", "قروه", 35.1664, 47.8044),
    City("kamyaran", "Kamyaran", "کامیاران", 34.7953, 46.9369),
    City("bijar", "Bijar", "بیجار", 35.8728, 47.6028),
    City("eslamabad-e-gharb", "Eslamabad-e Gharb", "اسلام\u200cآباد غرب", 34.1089, 46.5300),
    City("javanrud", "Javanrud", "جوانرود", 34.8067, 46.4914),
    City("kangavar", "Kangavar", "کنگاور", 34.5042, 47.9653),
    City("sarpol-e-zahab", "Sarpol-e Zahab", "سرپل ذهاب", 34.4614, 45.8647),
    City("borujerd", "Borujerd", "بروجرد", 33.8972, 48.7514),
    City("dorud", "Dorud", "دورود", 33.4933, 49.0750),
    City("aligudarz", "Aligudarz", "الیگودرز", 33.4006, 49.6947),
    City("kuhdasht", "Kuhdasht", "کوهدشت", 33.5300, 47.6000),
    City("malayer", "Malayer", "ملایر", 34.2942, 48.8200),
    City("nahavand", "Nahavand", "نهاوند", 34.1883, 48.3769),
    City("tuyserkan", "Tuyserkan", "تویسرکان", 34.5511, 48.4436),
    City("asadabad", "Asadabad", "اسدآباد", 34.7825, 48.1200),
    City("saveh", "Saveh", "ساوه", 35.0214, 50.3567),
    City("khomein", "Khomein", "خمین", 33.6389, 50.0800),
    City("takestan", "Takestan", "تاکستان", 36.0694, 49.6958),
    City("abhar", "Abhar", "ابهر", 36.1467, 49.2181),
    City("parsabad", "Parsabad", "پارس\u200cآباد", 39.6489, 47.9114),
    City("meshginshahr", "Meshginshahr", "مشگین\u200cشهر", 38.3989, 47.6819),
    City("anzali", "Bandar-e Anzali", "بندر انزلی", 37.4731, 49.4578, ("bandar-anzali",)),
    City("lahijan", "Lahijan", "لاهیجان", 37.2072, 50.0039),
    City("langarud", "Langarud", "لنگرود", 37.1956, 50.1525),
    City("astara", "Astara", "آستارا", 38.4308, 48.8700),
    City("babol", "Babol", "بابل", 36.5511, 52.6786),
    City("amol", "Amol", "آمل", 36.4697, 52.3508),
    City("qaemshahr", "Qaemshahr", "قائم\u200cشهر", 36.4631, 52.8600, ("ghaemshahr",)),
    City("behshahr", "Behshahr", "بهشهر", 36.6922, 53.5525),
    City("chalus", "Chalus", "چالوس", 36.6550, 51.4203),
    City("nowshahr", "Nowshahr", "نوشهر", 36.6486, 51.4961),
    City("babolsar", "Babolsar", "بابلسر", 36.6992, 52.6500),
    City("tonekabon", "Tonekabon", "تنکابن", 36.8164, 50.8739),
    City("ramsar", "Ramsar", "رامسر", 36.9181, 50.6481),
    City("neka", "Neka", "نکا", 36.6508, 53.2992),
    City("gonbad-e-kavus", "Gonbad-e Kavus", "گنبد کاووس", 37.2500, 55.1672, ("gonbad",)),
    City("shahrud", "Shahrud", "شاهرود", 36.4181, 54.9764, ("shahroud",)),
    City("damghan", "Damghan", "دامغان", 36.1681, 54.3481),
    City("garmsar", "Garmsar", "گرمسار", 35.2167, 52.3333),
    City("sirjan", "Sirjan", "سیرجان", 29.4514, 55.6808),
    City("rafsanjan", "Rafsanjan", "رفسنجان", 30.4067, 55.9939),
    City("jiroft", "Jiroft", "جیرفت", 28.6781, 57.7406),
    City("bam", "Bam", "بم", 29.1061, 58.3569),
    City("zarand", "Zarand", "زرند", 30.8128, 56.5639),
    City("shahr-e-babak", "Shahr-e Babak", "شهربابک", 30.1164, 55.1186),
    City("minab", "Minab", "میناب", 27.1311, 57.0872),
    City("qeshm", "Qeshm", "قشم", 26.9492, 56.2692),
    City("bandar-lengeh", "Bandar Lengeh", "بندر لنگه", 26.5621, 54.8838),
    City("zabol", "Zabol", "زابل", 31.0306, 61.4950),
    City("iranshahr", "Iranshahr", "ایرانشهر", 27.2025, 60.6847),
    City("chabahar", "Chabahar", "چابهار", 25.2919, 60.6431),
    City("saravan", "Saravan", "سراوان", 27.3708, 62.3308),
    City("khash", "Khash", "خاش", 28.2211, 61.2158),
    City("borazjan", "Borazjan", "برازجان", 29.2700, 51.2189),
    City("genaveh", "Bandar Ganaveh", "بندر گناوه", 29.5847, 50.5169, ("ganaveh",)),
    City("kangan", "Bandar Kangan", "بندر کنگان", 27.8339, 52.0628),
    City("dogonbadan", "Dogonbadan", "دوگنبدان", 30.3586, 50.7981, ("gachsaran",)),
    City("dehdasht", "Dehdasht", "دهدشت", 30.7936, 50.5650),
    City("borujen", "Borujen", "بروجن", 31.9683, 51.2894),
    City("meybod", "Meybod", "میبد", 32.2500, 54.0167),
    City("ardakan", "Ardakan", "اردکان", 32.3094, 54.0186),
    City("bafq", "Bafq", "بافق", 31.6053, 55.4028),
    City("eslamshahr", "Eslamshahr", "اسلامشهر", 35.5522, 51.2350),
    City("shahriar", "Shahriar", "شهریار", 35.6597, 51.0592),
    City("varamin", "Varamin", "ورامین", 35.3242, 51.6458),
    City("pakdasht", "Pakdasht", "پاکدشت", 35.4786, 51.6833),
    City("damavand", "Damavand", "دماوند", 35.7178, 52.0650),
)


@dataclass(frozen=True)
class PrayerTimes:
    place: str
    date: datetime.date
    times: dict[str, str]  # "fajr" -> "05:43", ...
    source: str  # "time.ir" or "computed"
    place_fa: str = ""  # the Persian name of the place


def _simplify(text: str) -> str:
    return "".join(character for character in text.lower() if character not in " -_'\u200c")


_COORDINATES = re.compile(
    r"\s*(?:(?P<name>[^@]+?)\s*@\s*)?(?P<latitude>[-+]?\d+(?:\.\d+)?)\s*,\s*(?P<longitude>[-+]?\d+(?:\.\d+)?)\s*"
)
_ASCII_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫", "01234567890123456789.")


def place(text: str) -> City | None:
    """A place given by its coordinates, "34.52,58.18", or with a name, "Bajestan@34.52,58.18".

    Its prayer times are computed in Iran's time. Returns None when the text is not coordinates.
    """
    match = _COORDINATES.fullmatch(text.translate(_ASCII_DIGITS))
    if not match:
        return None
    latitude, longitude = float(match["latitude"]), float(match["longitude"])
    if not (-65 <= latitude <= 65 and -180 <= longitude <= 180):
        raise LookupError("the latitude must be between -65 and 65 and the longitude between -180 and 180")
    name = (match["name"] or "").strip()
    point = f"{latitude:.4f},{longitude:.4f}"
    shown = name or f"{latitude:.2f}, {longitude:.2f}"
    return City(f"{name}@{point}" if name else point, shown, shown, latitude, longitude)


def find_city(text: str) -> City:
    """Finds a city by its English or Persian name (a unique beginning is enough), or a place by its
    coordinates (see ``place``)."""
    located = place(text)
    if located is not None:
        return located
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
    raise LookupError(f"unknown city {text!r}; `tir azan --list` shows the cities, or give NAME@LATITUDE,LONGITUDE")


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
        place_fa=city.name_fa,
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
