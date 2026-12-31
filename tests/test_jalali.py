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
        self.assertEqual(jalali.from_gregorian(last + datetime.timedelta(days=-1))[0], jalali.MAX_YEAR)
        with self.assertRaises(ValueError):
            jalali.from_gregorian(last + datetime.timedelta(days=1))


class OfflineSnapshotTest(unittest.TestCase):
    def test_dey_1405(self):
        snapshot = jalali.offline_snapshot(datetime.date(2026, 12, 31))
        self.assertEqual((snapshot.solar.year, snapshot.solar.month, snapshot.solar.day), (1405, 10, 10))
        self.assertEqual(snapshot.solar.weekday, 5)  # Thursday
        self.assertIsNone(snapshot.hijri)
        self.assertEqual(len(snapshot.days), 35)
        self.assertEqual([day.solar for day in snapshot.days[:4]], [28, 29, 30, 1])
        self.assertEqual([day.in_month for day in snapshot.days[:4]], [False, False, False, True])
        today = [day for day in snapshot.days if day.is_today]
        self.assertEqual([(day.solar, day.gregorian) for day in today], [(10, 31)])
        fridays = [day.solar for day in snapshot.days if day.is_weekend]
        self.assertEqual(fridays, [4, 11, 18, 25, 2])
        self.assertEqual(snapshot.months, {"solar": [[10, 1405]], "gregorian": [[12, 2026], [1, 2027]]})

    def test_grid_is_whole_weeks_starting_on_saturday(self):
        date = datetime.date(2024, 1, 1)
        while date < datetime.date(2028, 1, 1):
            snapshot = jalali.offline_snapshot(date)
            days = snapshot.days
            self.assertIn(len(days), (35, 42))
            today_index = [index for index, day in enumerate(days) if day.is_today]
            self.assertEqual(len(today_index), 1)
            first_cell = date - datetime.timedelta(days=today_index[0])
            self.assertEqual(saturday_based_weekday(first_cell), 0)
            self.assertEqual(saturday_based_weekday(date), snapshot.solar.weekday)
            in_month = [day.solar for day in days if day.in_month]
            month_length = jalali.month_length(snapshot.solar.year, snapshot.solar.month)
            self.assertEqual(in_month, list(range(1, month_length + 1)))
            date += datetime.timedelta(days=17)

    def test_fixed_holidays(self):
        snapshot = jalali.offline_snapshot(datetime.date(2027, 3, 22))  # 2 Farvardin 1406
        holidays = sorted(day.solar for day in snapshot.days if day.in_month and day.is_holiday)
        self.assertEqual(holidays, [1, 2, 3, 4, 12, 13])
        self.assertEqual(len(snapshot.events), 6)


if __name__ == "__main__":
    unittest.main()
