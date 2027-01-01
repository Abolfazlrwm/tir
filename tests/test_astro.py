import datetime
import unittest

from tir import astro, jalali

# Moments of Tahvil-e Sal announced by the University of Tehran (Iran Standard Time).
ANNOUNCED = {
    1399: datetime.datetime(2020, 3, 20, 7, 19, 37),
    1400: datetime.datetime(2021, 3, 20, 13, 7, 28),
    1401: datetime.datetime(2022, 3, 20, 19, 3, 26),
    1402: datetime.datetime(2023, 3, 21, 0, 54, 28),
    1403: datetime.datetime(2024, 3, 20, 6, 36, 26),
    1404: datetime.datetime(2025, 3, 20, 12, 31, 30),
    1405: datetime.datetime(2026, 3, 20, 18, 15, 59),
    1406: datetime.datetime(2027, 3, 20, 23, 54, 18),
    1407: datetime.datetime(2028, 3, 20, 5, 46, 32),
    1408: datetime.datetime(2029, 3, 20, 11, 31, 3),
    1409: datetime.datetime(2030, 3, 20, 17, 21, 15),
}


class TahvilTest(unittest.TestCase):
    def test_announced_moments(self):
        for year, announced in ANNOUNCED.items():
            with self.subTest(year=year):
                error = (astro.tahvil(year) - announced).total_seconds()
                self.assertLess(abs(error), 60)

    def test_the_noon_rule_gives_the_calendar_of_tir(self):
        # The year begins on the day of the equinox when it comes before noon in Tehran.
        for year in range(jalali.MIN_YEAR, jalali.MAX_YEAR + 1):
            moment = astro.tahvil(year)
            first_day = moment.date() if moment.hour < 12 else moment.date() + datetime.timedelta(days=1)
            self.assertEqual(first_day, jalali.nowruz(year), year)

    def test_next_tahvil(self):
        year, moment = astro.next_tahvil(datetime.datetime(2026, 12, 31, 16, 0))
        self.assertEqual(year, 1406)
        self.assertEqual(astro.to_minute(moment), datetime.datetime(2027, 3, 20, 23, 55))
        # 1 Farvardin 1402 began before its Tahvil, which came at 00:54.
        self.assertEqual(astro.next_tahvil(datetime.datetime(2023, 3, 21, 0, 30))[0], 1402)
        self.assertEqual(astro.next_tahvil(datetime.datetime(2023, 3, 21, 1, 0))[0], 1403)
        self.assertIsNone(astro.next_tahvil(datetime.datetime(2255, 3, 21, 12, 0)))

    def test_to_minute(self):
        self.assertEqual(astro.to_minute(datetime.datetime(2027, 1, 1, 8, 0, 29)), datetime.datetime(2027, 1, 1, 8, 0))
        self.assertEqual(astro.to_minute(datetime.datetime(2027, 1, 1, 8, 0, 30)), datetime.datetime(2027, 1, 1, 8, 1))

    def test_delta_t(self):
        self.assertAlmostEqual(astro.delta_t(2025), 69.2, delta=1)
        self.assertAlmostEqual(astro.delta_t(1900), -2.8, delta=1)
        self.assertGreater(astro.delta_t(2150), astro.delta_t(2050))

    def test_range(self):
        with self.assertRaises(ValueError):
            astro.tahvil(1100)


if __name__ == "__main__":
    unittest.main()
