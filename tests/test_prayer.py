import datetime
import os
import unittest
from unittest import mock

from tir import prayer

# Tehran on 10 Dey 1405 (2026-12-31), from the prayer times page of time.ir.
OFFICIAL_TEHRAN = {
    "fajr": "05:43",
    "sunrise": "07:14",
    "dhuhr": "12:07",
    "sunset": "17:01",
    "maghrib": "17:20",
    "midnight": "23:22",
}


def minutes(text):
    hour, minute = (int(part) for part in text.split(":"))
    return hour * 60 + minute


# Gonabad on 11 Dey 1405 (2027-01-01), method of the Institute of Geophysics (date-converter.com).
REFERENCE_GONABAD = {"fajr": "05:13", "sunrise": "06:42", "dhuhr": "11:39", "maghrib": "16:56"}


class ComputeTest(unittest.TestCase):
    def test_tehran_is_within_a_minute_of_time_ir(self):
        computed = prayer.compute(prayer.find_city("tehran"), datetime.date(2026, 12, 31))
        self.assertEqual(computed.source, "computed")
        for name, official in OFFICIAL_TEHRAN.items():
            with self.subTest(name=name):
                self.assertLessEqual(abs(minutes(computed.times[name]) - minutes(official)), 1)

    def test_gonabad_matches_the_reference(self):
        computed = prayer.compute(prayer.find_city("gonabad"), datetime.date(2027, 1, 1))
        for name, expected in REFERENCE_GONABAD.items():
            with self.subTest(name=name):
                self.assertLessEqual(abs(minutes(computed.times[name]) - minutes(expected)), 1)

    def test_times_are_in_order_all_year(self):
        city = prayer.find_city("mashhad")
        date = datetime.date(2026, 3, 21)
        while date < datetime.date(2027, 3, 21):
            hours = prayer.compute_hours(date, city.latitude, city.longitude)
            names = [name for name, _, _ in prayer.PRAYERS]
            values = [hours[name] for name in names]
            self.assertEqual(values, sorted(values), date)
            date += datetime.timedelta(days=11)

    def test_east_is_earlier(self):
        date = datetime.date(2026, 12, 31)
        mashhad = prayer.compute(prayer.find_city("mashhad"), date)
        tabriz = prayer.compute(prayer.find_city("tabriz"), date)
        self.assertLess(minutes(mashhad.times["dhuhr"]), minutes(tabriz.times["dhuhr"]))

    def test_utc_offset(self):
        self.assertEqual(prayer.utc_offset(datetime.date(2026, 6, 1)), 3.5)  # no more daylight saving time
        self.assertIn(prayer.utc_offset(datetime.date(2021, 6, 1)), (3.5, 4.5))  # 4.5 with a time zone database

    def test_clock(self):
        self.assertEqual(prayer.clock(5.5), "05:30")
        self.assertEqual(prayer.clock(23.999), "00:00")
        self.assertEqual(prayer.clock(24.25), "00:15")


class NextAzanTest(unittest.TestCase):
    def setUp(self):
        self.city = prayer.find_city("gonabad")

    def test_today_and_tomorrow(self):
        morning = datetime.datetime(2026, 12, 31, 7, 13, 5)
        self.assertEqual(prayer.next_azan(self.city, morning), ("dhuhr", datetime.datetime(2026, 12, 31, 11, 38)))
        evening = datetime.datetime(2026, 12, 31, 18, 0)
        self.assertEqual(prayer.next_azan(self.city, evening), ("fajr", datetime.datetime(2027, 1, 1, 5, 13)))

    def test_sunrise_and_sunset_are_not_azans(self):
        before_sunrise = datetime.datetime(2026, 12, 31, 6, 0)
        self.assertEqual(prayer.next_azan(self.city, before_sunrise)[0], "dhuhr")

    def test_official_times_of_today(self):
        official = prayer.PrayerTimes("Tehran", datetime.date(2026, 12, 31), dict(OFFICIAL_TEHRAN), "time.ir")
        tehran = prayer.find_city("tehran")
        key, moment = prayer.next_azan(tehran, datetime.datetime(2026, 12, 31, 17, 0), official)
        self.assertEqual((key, f"{moment:%H:%M}"), ("maghrib", "17:20"))  # 17:21 when computed

    def test_labels_and_default_city(self):
        self.assertEqual(prayer.label("dhuhr"), "Azan-e Zohr")
        self.assertEqual(prayer.label("dhuhr", persian=True), "اذان ظهر")
        with mock.patch.dict(os.environ, {"TIR_CITY": "گناباد"}):
            self.assertEqual(prayer.default_city().key, "gonabad")
        with mock.patch.dict(os.environ, {"TIR_CITY": ""}):
            self.assertEqual(prayer.default_city().key, "tehran")
        with mock.patch.dict(os.environ, {"TIR_CITY": "atlantis"}), self.assertRaises(LookupError):
            prayer.default_city()


class CityTest(unittest.TestCase):
    def test_find(self):
        self.assertEqual(prayer.find_city("Shiraz").key, "shiraz")
        self.assertEqual(prayer.find_city("شیراز").key, "shiraz")
        self.assertEqual(prayer.find_city("esfahan").key, "isfahan")
        self.assertEqual(prayer.find_city("bandar abbas").key, "bandar-abbas")
        self.assertEqual(prayer.find_city("mash").key, "mashhad")
        self.assertEqual(prayer.find_city("خرم آباد").key, "khorramabad")
        self.assertEqual(prayer.find_city("Gonabad").key, "gonabad")
        self.assertEqual(prayer.find_city("گناباد").key, "gonabad")

    def test_ambiguous_and_unknown(self):
        with self.assertRaises(LookupError):
            prayer.find_city("ker")  # Kerman, Kermanshah
        with self.assertRaises(LookupError):
            prayer.find_city("paris")
        with self.assertRaises(LookupError):
            prayer.find_city("  ")

    def test_all_cities(self):
        self.assertEqual(len(prayer.CITIES), 32)  # the 31 province capitals and Gonabad
        self.assertEqual(len({city.key for city in prayer.CITIES}), 32)
        for city in prayer.CITIES:
            self.assertTrue(25 < city.latitude < 40 and 44 < city.longitude < 64, city)


class NextPrayerTest(unittest.TestCase):
    def times(self, midnight="23:22"):
        values = dict(OFFICIAL_TEHRAN, midnight=midnight)
        return prayer.PrayerTimes("Tehran", datetime.date(2026, 12, 31), values, "time.ir")

    def test_next(self):
        now = datetime.datetime(2026, 12, 31, 12, 30)
        self.assertEqual(prayer.next_prayer(self.times(), now)[0], "sunset")
        self.assertIsNone(prayer.next_prayer(self.times(), datetime.datetime(2026, 12, 31, 23, 50)))

    def test_midnight_after_midnight(self):
        moments = dict(prayer.moments(self.times("00:10")))
        self.assertEqual(moments["midnight"], datetime.datetime(2027, 1, 1, 0, 10))


if __name__ == "__main__":
    unittest.main()
