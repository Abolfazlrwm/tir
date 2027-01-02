import datetime
import unittest

from tir import i18n


class PersianTest(unittest.TestCase):
    def test_digits(self):
        self.assertEqual(i18n.digits("1405/10/12 at 05:14"), "۱۴۰۵/۱۰/۱۲ at ۰۵:۱۴")

    def test_durations(self):
        self.assertEqual(i18n.duration(datetime.timedelta(hours=2, minutes=16)), "۲ ساعت و ۱۶ دقیقه")
        self.assertEqual(i18n.duration(datetime.timedelta(minutes=46)), "۴۶ دقیقه")
        self.assertEqual(i18n.duration(datetime.timedelta(hours=3)), "۳ ساعت")
        self.assertEqual(i18n.duration(datetime.timedelta(seconds=-5)), "۰ دقیقه")
        self.assertEqual(i18n.duration(datetime.timedelta(minutes=1, seconds=5), seconds=True), "۱ دقیقه و ۵ ثانیه")
        self.assertEqual(i18n.days_duration(datetime.timedelta(days=78, hours=3, minutes=20)), "۷۸ روز و ۳ ساعت")
        self.assertEqual(i18n.days_duration(datetime.timedelta(hours=3, minutes=20)), "۳ ساعت و ۲۰ دقیقه")
        self.assertEqual(i18n.later("۴۶ دقیقه"), "۴۶ دقیقه دیگر")

    def test_relative_days(self):
        words = [i18n.relative_days(days) for days in (0, 1, 2, -1, 12, -3)]
        self.assertEqual(words, ["امروز", "فردا", "پس\u200cفردا", "دیروز", "۱۲ روز دیگر", "۳ روز پیش"])


if __name__ == "__main__":
    unittest.main()
