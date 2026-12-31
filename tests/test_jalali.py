import datetime
import unittest

from tir import jalali
from tir.model import saturday_based_weekday

KNOWN_DATES = [
    ((1304, 1, 1), datetime.date(1925, 3, 21)),
    ((1357, 11, 22), datetime.date(1979, 2, 11)),
    ((1399, 12, 30), datetime.date(2021, 3, 20)),
    ((1400, 1, 1), datetime.date(2021, 3, 21)),
    ((1403, 1, 1), datetime.date(2024, 3, 20)),
    ((1403, 12, 30), datetime.date(2025, 3, 20)),
    ((1404, 1, 1), datetime.date(2025, 3, 21)),
    ((1405, 10, 10), datetime.date(2026, 12, 31)),
]


class ConversionTest(unittest.TestCase):
    def test_known_dates(self):
        for solar, gregorian in KNOWN_DATES:
            with self.subTest(solar=solar):
                self.assertEqual(jalali.to_gregorian(*solar), gregorian)
                self.assertEqual(jalali.from_gregorian(gregorian), solar)

    def test_leap_years(self):
        for year in (1370, 1375, 1379, 1383, 1387, 1391, 1395, 1399, 1403, 1408):
            self.assertTrue(jalali.is_leap(year), year)
        for year in (1400, 1401, 1402, 1404, 1405, 1406, 1407):
            self.assertFalse(jalali.is_leap(year), year)
        self.assertEqual(jalali.year_length(1403), 366)
        self.assertEqual(jalali.year_length(1405), 365)

    def test_every_day_round_trips(self):
        expected = jalali.to_gregorian(1300, 1, 1)
        failures = []
        for year in range(1300, 1501):
            for month in range(1, 13):
                for day in range(1, jalali.month_length(year, month) + 1):
                    date = jalali.to_gregorian(year, month, day)
                    if date != expected or jalali.from_gregorian(date) != (year, month, day):
                        failures.append((year, month, day, date, expected))
                    expected += datetime.timedelta(days=1)
        self.assertEqual(failures, [])

    def test_day_of_year_and_nowruz(self):
        self.assertEqual(jalali.day_of_year(1, 1), 1)
        self.assertEqual(jalali.day_of_year(7, 1), 187)
        self.assertEqual(jalali.day_of_year(10, 10), 286)
        self.assertEqual(jalali.day_of_year(12, 30), 366)
        self.assertEqual(jalali.nowruz(1406), datetime.date(2027, 3, 21))

    def test_invalid_dates(self):
        with self.assertRaises(ValueError):
            jalali.to_gregorian(1404, 12, 30)  # 1404 is not a leap year
        with self.assertRaises(ValueError):
            jalali.to_gregorian(1404, 13, 1)
        with self.assertRaises(ValueError):
            jalali.to_gregorian(1700, 1, 1)
        with self.assertRaises(ValueError):
            jalali.from_gregorian(datetime.date(1800, 1, 1))

    def test_whole_supported_range(self):
        first = jalali.to_gregorian(jalali.MIN_YEAR, 1, 1)
        last = jalali.to_gregorian(jalali.MAX_YEAR, 12, jalali.month_length(jalali.MAX_YEAR, 12))
        self.assertEqual(first, datetime.date(1831, 3, 21))
        self.assertEqual(jalali.from_gregorian(last)[0], jalali.MAX_YEAR)
        with self.assertRaises(ValueError):
            jalali.from_gregorian(last + datetime.timedelta(days=1))


class OfflineCalendarTest(unittest.TestCase):
    def test_dey_1405(self):
        snapshot = jalali.offline_snapshot(datetime.date(2026, 12, 31))
        self.assertEqual((snapshot.solar.year, snapshot.solar.month, snapshot.solar.day), (1405, 10, 10))
        self.assertEqual(snapshot.solar.weekday, 5)  # Thursday
        self.assertIsNone(snapshot.hijri)
        days = snapshot.calendar.days
        self.assertEqual(len(days), 35)
        self.assertEqual([day.solar for day in days[:4]], [28, 29, 30, 1])
        self.assertEqual([day.in_month for day in days[:4]], [False, False, False, True])
        self.assertEqual([(day.solar, day.gregorian) for day in days if day.is_today], [(10, 31)])
        self.assertEqual([day.solar for day in days if day.is_weekend], [4, 11, 18, 25, 2])
        self.assertEqual(snapshot.calendar.months, {"solar": [[10, 1405]], "gregorian": [[12, 2026], [1, 2027]]})

    def test_grids_are_whole_weeks_from_saturday(self):
        date = datetime.date(2024, 1, 1)
        while date < datetime.date(2028, 1, 1):
            calendar = jalali.offline_snapshot(date).calendar
            self.assertIn(len(calendar.days), (35, 42))
            today_index = [index for index, day in enumerate(calendar.days) if day.is_today]
            self.assertEqual(len(today_index), 1)
            self.assertEqual(saturday_based_weekday(date - datetime.timedelta(days=today_index[0])), 0)
            in_month = [day.solar for day in calendar.in_month_days()]
            self.assertEqual(in_month, list(range(1, jalali.month_length(calendar.year, calendar.month) + 1)))
            date += datetime.timedelta(days=17)

    def test_fixed_holidays(self):
        calendar = jalali.month_calendar(1406, 1)
        holidays = [day.solar for day in calendar.in_month_days() if day.is_holiday]
        self.assertEqual(holidays, [1, 2, 3, 4, 12, 13])
        self.assertEqual(len(calendar.events), 6)

    def test_year_calendar(self):
        year = jalali.year_calendar(1405, datetime.date(2026, 12, 31))
        self.assertEqual([month.month for month in year.months], list(range(1, 13)))
        self.assertEqual(sum(len(month.in_month_days()) for month in year.months), 365)
        self.assertEqual(sum(day.is_today for month in year.months for day in month.days), 1)
        self.assertIsNone(year.hijri_date(10, 10))


if __name__ == "__main__":
    unittest.main()
