import datetime
import unittest

import helpers
from tir import agenda, events, jalali, timeir
from tir.style import UNICODE_GLYPHS, Painter

PLAIN = Painter(None, UNICODE_GLYPHS)
TODAY = helpers.TODAY  # 10 Dey 1405


class FakeData:
    """The calendar of 1405 of the helpers, and the offline calendar for other years."""

    def year(self, number):
        if number == helpers.YEAR:
            return timeir.parse_year_page(helpers.year_page())
        return jalali.year_calendar(number)


class AgendaTest(unittest.TestCase):
    def test_collect(self):
        reminders = [events.parse_line("yearly 1370/10/12 Sara's birthday"), events.parse_line("1405/10/11 Dentist")]
        items = agenda.collect(FakeData(), TODAY, 120, reminders)
        kinds = [(jalali.from_gregorian(item.date)[1:], item.kind, item.title) for item in items]
        self.assertEqual(kinds[0], ((10, 11), "yours", "Dentist"))
        self.assertEqual(kinds[1], ((10, 12), "yours", "Sara's birthday (35)"))
        self.assertIn(((10, 16), "holiday", "Mab'ath"), kinds)
        self.assertIn(((11, 19), "special", "Ramadan begins"), kinds)
        self.assertIn(((12, 25), "special", "Chaharshanbe Suri"), kinds)
        self.assertIn(((12, 29), "special", "Tahvil-e Sal 1406 at 23:55 (Tehran time)"), kinds)
        self.assertIn(((1, 1), "holiday", "Nowruz"), kinds)  # from the offline calendar of 1406
        dates = [item.date for item in items]
        self.assertEqual(dates, sorted(dates))
        self.assertTrue(all(TODAY <= date <= TODAY + datetime.timedelta(days=120) for date in dates))

    def test_occasions_and_persian(self):
        items = agenda.collect(FakeData(), TODAY, 10, occasions=True, persian=True)
        titles = [item.title for item in items]
        self.assertIn("مبعث رسول اکرم (ص)", titles)
        self.assertTrue(any(item.kind == "occasion" for item in items))
        self.assertFalse(any("[" in title for title in titles))  # no years in brackets

    def test_view(self):
        reminders = [events.parse_line("1405/10/16 Lunch")]
        items = agenda.collect(FakeData(), TODAY, 30, reminders)
        lines = agenda.view(items, TODAY, 30, PLAIN)
        self.assertEqual(lines[0], "  Agenda · 10 Dey \u2013 10 Bahman 1405")
        mabath = next(line for line in lines if "Mab'ath" in line)
        self.assertRegex(mabath, r"in 6 days\s+4-Shanbeh\s+16 Dey\s+Mab'ath \*")
        lunch = next(line for line in lines if "Lunch" in line)
        self.assertTrue(lunch.strip().startswith("Lunch"))  # the same day: written once
        self.assertIn("* = official holiday", lines[-2])
        empty = agenda.view([], TODAY, 3, PLAIN)
        self.assertIn("No holidays or events", empty[-1])

    def test_persian_view(self):
        items = agenda.collect(FakeData(), TODAY, 30, persian=True)
        lines = agenda.view(items, TODAY, 30, PLAIN, persian=True)
        self.assertIn("برنامهٔ روزهای پیش رو", lines[0])
        self.assertTrue(any("۶ روز دیگر" in line and "مبعث" in line for line in lines))
        visual = Painter(None, UNICODE_GLYPHS, "visual")
        rows = agenda.view(items, TODAY, 30, visual, persian=True, width=100)
        self.assertTrue(all(len(row) <= 100 for row in rows))
        self.assertTrue(rows[2].endswith(visual.fa("۶ روز دیگر")))  # from right to left, against the right edge


if __name__ == "__main__":
    unittest.main()
