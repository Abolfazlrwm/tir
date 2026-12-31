import json
import unittest

import helpers
from tir import jalali, timeir


class HomePageTest(unittest.TestCase):
    def check(self, snapshot):
        self.assertEqual(snapshot.source, "time.ir")
        self.assertEqual((snapshot.solar.year, snapshot.solar.month, snapshot.solar.day), (1405, 10, 10))
        self.assertEqual((snapshot.gregorian.year, snapshot.gregorian.month, snapshot.gregorian.day), (2026, 12, 31))
        self.assertEqual((snapshot.hijri.year, snapshot.hijri.month, snapshot.hijri.day), (1448, 7, 21))
        self.assertEqual(snapshot.solar.weekday, 5)
        calendar = snapshot.calendar
        self.assertEqual((calendar.year, calendar.month, len(calendar.days)), (1405, 10, 35))
        today = [day for day in calendar.days if day.is_today]
        self.assertEqual([(day.solar, day.gregorian, day.hijri) for day in today], [(10, 31, 21)])
        self.assertEqual([day.solar for day in calendar.days if day.is_holiday], [2, 16])
        self.assertEqual(calendar.events_on(10)[0].title, "Event of 10 Dey")
        self.assertEqual(snapshot.quote.text, "A short\nquote & more.")
        self.assertEqual(snapshot.quote.author, "First Last")

    def test_referenced_calendar(self):
        self.check(timeir.parse_homepage(helpers.home_page()))

    def test_inline_calendar(self):
        calendar = helpers.month_payload(jalali.month_calendar(1405, 10, helpers.TODAY), helpers.events_of(10))
        self.check(timeir.parse_homepage(helpers.home_page(json.dumps(calendar, ensure_ascii=False))))

    def test_bases_in_another_order(self):
        calendar = helpers.month_payload(jalali.month_calendar(1405, 10, helpers.TODAY), helpers.events_of(10))
        calendar.update({"base1": 1, "base2": 0})
        for day in calendar["day_list"]:
            day["index_in_base1"], day["index_in_base2"] = day["index_in_base2"], day["index_in_base1"]
        self.check(timeir.parse_homepage(helpers.home_page(json.dumps(calendar, ensure_ascii=False))))

    def test_quote_of_an_unknown_author(self):
        page = helpers.home_page(quote={"text": "Text", "author": {"firstname": ".", "lastname": "..."}})
        quote = timeir.parse_homepage(page).quote
        self.assertEqual((quote.text, quote.author), ("Text", ""))

    def test_missing_quote(self):
        page = helpers.home_page().replace("brainyQuote", "somethingElse")
        self.assertIsNone(timeir.parse_homepage(page).quote)

    def test_page_without_data(self):
        with self.assertRaises(timeir.TimeIrFormatError):
            timeir.parse_homepage("<html><body>Hello</body></html>")

    def test_missing_calendar(self):
        with self.assertRaises(timeir.TimeIrFormatError):
            timeir.parse_homepage(helpers.home_page().replace("defaultCalendar", "otherCalendar"))

    def test_changed_day_format(self):
        calendar = helpers.month_payload(jalali.month_calendar(1405, 10))
        for day in calendar["day_list"]:
            del day["index_in_base2"]
        with self.assertRaises(timeir.TimeIrFormatError):
            timeir.parse_homepage(helpers.home_page(json.dumps(calendar)))

    def test_incomplete_weeks(self):
        calendar = helpers.month_payload(jalali.month_calendar(1405, 10))
        calendar["day_list"] = calendar["day_list"][:30]
        with self.assertRaises(timeir.TimeIrFormatError):
            timeir.parse_homepage(helpers.home_page(json.dumps(calendar)))

    def test_clean_text(self):
        self.assertEqual(timeir.clean_text("<p>a&nbsp;b</p><p> c <b>d</b></p>"), "a b\nc d")
        self.assertEqual(timeir.clean_text("x<br/>y"), "x\ny")


class YearPageTest(unittest.TestCase):
    def test_year(self):
        year = timeir.parse_year_page(helpers.year_page())
        self.assertEqual((year.year, year.source, len(year.months)), (1405, "time.ir", 12))
        self.assertEqual(len(year.hijri_days), 365)
        self.assertEqual(year.hijri_date(1, 1), (1447, 10, 1))
        self.assertEqual(year.hijri_date(10, 10), (1448, 7, 21))
        self.assertEqual(year.hijri_date(12, 19), (1448, 10, 1))
        self.assertEqual(year.hijri_date(12, 29), (1448, 10, 11))
        holidays = [
            (month.month, day.solar) for month in year.months for day in month.in_month_days() if day.is_holiday
        ]
        self.assertEqual(holidays, sorted(helpers.HOLIDAYS))

    def test_hijri_dates_that_do_not_match_the_events_are_dropped(self):
        months = helpers.year_payload()
        months[9]["event_list"][0]["hijri_day"] += 1
        year = timeir.parse_year_page(helpers.year_page(months))
        self.assertEqual(year.hijri_days, [])
        self.assertIsNone(year.hijri_date(10, 10))

    def test_hijri_dates_from_an_anchor_in_the_middle(self):
        months = helpers.year_payload()
        for month in months[:9]:
            for event in month["event_list"]:
                event.pop("hijri_year", None)
        year = timeir.parse_year_page(helpers.year_page(months))
        self.assertEqual(year.hijri_date(1, 1), (1447, 10, 1))  # found by walking backwards

    def test_wrong_number_of_months(self):
        with self.assertRaises(timeir.TimeIrFormatError):
            timeir.parse_year_page(helpers.year_page(helpers.year_payload()[:11]))

    def test_months_out_of_order(self):
        months = helpers.year_payload()
        months[0], months[1] = months[1], months[0]
        with self.assertRaises(timeir.TimeIrFormatError):
            timeir.parse_year_page(helpers.year_page(months))


class PrayerPageTest(unittest.TestCase):
    def test_times(self):
        data = timeir.parse_prayer_page(helpers.prayer_page())
        self.assertEqual(data["date"], [1405, 10, 10])
        self.assertEqual(data["times"]["fajr"], "05:43")
        self.assertEqual(data["times"]["midnight"], "23:22")

    def test_bad_time(self):
        page = helpers.prayer_page(
            {
                "azan_morning": "soon",
                "sunrise": "07:14",
                "azan_noon": "12:07",
                "sunset": "17:01",
                "azan_night": "17:20",
                "mid_night": "23:22",
            }
        )
        with self.assertRaises(timeir.TimeIrFormatError):
            timeir.parse_prayer_page(page)


if __name__ == "__main__":
    unittest.main()
