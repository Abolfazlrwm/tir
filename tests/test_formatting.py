import datetime
import json
import unittest

import helpers
from tir import formatting, holidays, prayer, timeir

NOW = datetime.datetime(2026, 12, 31, 16, 8, 32)


class ParseDateTest(unittest.TestCase):
    def test_forms(self):
        today = NOW.date()
        cases = {
            "1405/10/16": datetime.date(2027, 1, 6),
            "1405-1-1": datetime.date(2026, 3, 21),
            "۱۴۰۵/۱۰/۱۶": datetime.date(2027, 1, 6),
            "٢٠٢٧-٠١-٠٦": datetime.date(2027, 1, 6),
            "2027.1.6": datetime.date(2027, 1, 6),
            "today": today,
            "Tomorrow": today + datetime.timedelta(days=1),
            "فردا": today + datetime.timedelta(days=1),
            "yesterday": today - datetime.timedelta(days=1),
            "+80": datetime.date(2027, 3, 21),
            "-1": today - datetime.timedelta(days=1),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(formatting.parse_date(text, today), expected)

    def test_mistakes(self):
        for text in ("next week", "1405/13/1", "2027-02-30", "1404/12/30"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                formatting.parse_date(text, NOW.date())


class FormatTest(unittest.TestCase):
    def setUp(self):
        self.snapshot = timeir.parse_homepage(helpers.home_page())

    def test_fields(self):
        text = formatting.format_today(
            "{date} {weekday} {jmonth} | {gdate} {gmonth} | {hdate} {hmonth} | {doy}/{days_in_year} {progress}% {nowruz}",
            self.snapshot,
            NOW,
        )
        self.assertEqual(text, "1405/10/10 5-Shanbeh Dey | 2026-12-31 December | 1448/07/21 Rajab | 286/365 78% 80")

    def test_persian(self):
        text = formatting.format_today("{weekday_fa} {jd} {jmonth_fa} {jy}", self.snapshot, NOW, persian=True)
        self.assertEqual(text, "پنج‌شنبه ۱۰ دی ۱۴۰۵")

    def test_number_formats(self):
        self.assertEqual(formatting.format_today("{jm:02d}/{jd:02d} {time}", self.snapshot, NOW), "10/10 16:08")

    def test_mistakes(self):
        with self.assertRaisesRegex(ValueError, "unknown field"):
            formatting.format_today("{nothing}", self.snapshot, NOW)
        with self.assertRaisesRegex(ValueError, "invalid format"):
            formatting.format_today("{jmonth:d}", self.snapshot, NOW)

    def test_next_azan(self):
        city = prayer.find_city("gonabad")
        text = formatting.format_today("{azan} {azan_time} {azan_in} {city} {azan_fa}", self.snapshot, NOW, city=city)
        self.assertEqual(text, "Azan-e Maghreb 16:55 46m Gonabad اذان مغرب")
        self.assertEqual(formatting.format_today("[{azan}]", self.snapshot, NOW), "[]")
        data = json.loads(formatting.to_json(self.snapshot, NOW, city=city))
        self.assertEqual(data["next_azan"]["name"], "Azan-e Maghreb")
        self.assertEqual(data["next_azan"]["minutes_left"], 46)
        self.assertEqual(data["next_azan"]["city_fa"], "گناباد")

    def test_json(self):
        holiday = holidays.Holiday(1405, 10, 16, ["مبعث رسول اکرم (ص)"])
        data = json.loads(formatting.to_json(self.snapshot, NOW, holiday))
        self.assertEqual(data["jalali"]["date"], "1405/10/10")
        self.assertEqual(data["jalali"]["weekday_fa"], "پنج‌شنبه")
        self.assertEqual(data["gregorian"]["date"], "2026-12-31")
        self.assertEqual(data["hijri"]["month_name"], "Rajab")
        self.assertFalse(data["is_holiday"])
        self.assertEqual(data["events"], [{"title": "Event of 10 Dey", "is_holiday": False}])
        self.assertEqual(data["next_holiday"]["days_left"], 6)
        self.assertEqual(data["next_holiday"]["name"], "Mab'ath")
        self.assertEqual(data["days_to_nowruz"], 80)
        self.assertEqual(data["quote"]["author"], "First Last")


if __name__ == "__main__":
    unittest.main()
