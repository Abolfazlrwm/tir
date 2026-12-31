import datetime
import json
import unittest

from tir import jalali, timeir

TODAY = datetime.date(2026, 12, 31)  # 10 Dey 1405, 21 Rajab 1448


def calendar_data():
    offline = jalali.offline_snapshot(TODAY)
    day_list = []
    for index, day in enumerate(offline.days):
        day_list.append(
            {
                "index_in_base1": day.solar,
                "index_in_base2": day.gregorian,
                "index_in_base3": (index + 9) % 30 + 1,
                "enabled": day.in_month,
                "is_holiday": day.in_month and day.solar in (2, 16),
                "is_weekend": day.is_weekend,
                "is_today": day.is_today,
            }
        )
    return {
        "year": 1405,
        "month": 10,
        "day": 1,
        "base1": 0,
        "base2": 1,
        "base3": 2,
        "calendar_detail_list": [
            {"base": 0, "month_list": [{"month_index": 10, "year": 1405}]},
            {"base": 1, "month_list": [{"month_index": 12, "year": 2026}, {"month_index": 1, "year": 2027}]},
            {"base": 2, "month_list": [{"month_index": 7, "year": 1448}, {"month_index": 8, "year": 1448}]},
        ],
        "day_list": day_list,
        "event_list": [
            {"title": "Event  one", "jalali_day": 10, "jalali_month": 10, "is_holiday": False, "date_string": "10 Dey"},
            {"title": "Holiday", "jalali_day": 16, "jalali_month": 10, "is_holiday": True, "date_string": "27 Rajab"},
        ],
    }


def current_date_time():
    return {
        "gregorian": {"year": 2026, "month": 12, "day": 31},
        "jalali": {"year": 1405, "month": 10, "day": 10},
        "hijri": {"year": 1448, "month": 7, "day": 21},
    }


def quote():
    return {"text": "A short   quote.", "author": {"firstname": "First", "lastname": "Last"}}


def make_page(flight):
    """A page shaped like time.ir: the data is pushed in a script, split in two chunks."""
    middle = len(flight) // 2
    scripts = "".join(
        "<script>self.__next_f.push({})</script>".format(json.dumps([1, part], ensure_ascii=False))
        for part in (flight[:middle], flight[middle:])
    )
    return "<!DOCTYPE html><html><body><div>page</div><script>(self.__next_f=self.__next_f||[]).push([0])</script>{}</body></html>".format(
        scripts
    )


def build_flight(calendar_value='"$5a"'):
    """The payload: the calendar is either inline or a "$5a" reference to its own row."""
    props = json.dumps({"brainyQuote": quote(), "currentDateTime": current_date_time()}, ensure_ascii=False)
    lines = [
        '2e:["$","$L32",null,' + props + "]",
        '3f:["$","$L33",null,{"defaultCalendar":' + calendar_value + "}]",
        "5a:" + json.dumps(calendar_data(), ensure_ascii=False),
    ]
    return "\n".join(lines) + "\n"


class ParseTest(unittest.TestCase):
    def check_snapshot(self, snapshot):
        self.assertEqual(snapshot.source, "time.ir")
        self.assertEqual((snapshot.solar.year, snapshot.solar.month, snapshot.solar.day), (1405, 10, 10))
        self.assertEqual((snapshot.gregorian.year, snapshot.gregorian.month, snapshot.gregorian.day), (2026, 12, 31))
        self.assertEqual((snapshot.hijri.year, snapshot.hijri.month, snapshot.hijri.day), (1448, 7, 21))
        self.assertEqual(snapshot.solar.weekday, 5)
        self.assertEqual(len(snapshot.days), 35)
        today = [day for day in snapshot.days if day.is_today]
        self.assertEqual(len(today), 1)
        self.assertEqual((today[0].solar, today[0].gregorian), (10, 31))
        self.assertEqual([day.solar for day in snapshot.days if day.is_holiday], [2, 16])
        self.assertEqual(snapshot.events[0].title, "Event one")
        self.assertTrue(snapshot.events[1].is_holiday)
        self.assertEqual(snapshot.quote.text, "A short quote.")
        self.assertEqual(snapshot.quote.author, "First Last")
        self.assertEqual(snapshot.months["hijri"], [[7, 1448], [8, 1448]])

    def test_referenced_calendar(self):
        self.check_snapshot(timeir.parse_homepage(make_page(build_flight())))

    def test_inline_calendar(self):
        inline = json.dumps(calendar_data(), ensure_ascii=False)
        self.check_snapshot(timeir.parse_homepage(make_page(build_flight(inline))))

    def test_bases_in_another_order(self):
        calendar = calendar_data()
        calendar.update({"base1": 1, "base2": 0})
        for day in calendar["day_list"]:
            day["index_in_base1"], day["index_in_base2"] = day["index_in_base2"], day["index_in_base1"]
        page = make_page(build_flight(json.dumps(calendar)))
        self.check_snapshot(timeir.parse_homepage(page))

    def test_missing_quote_is_allowed(self):
        flight = build_flight().replace('"brainyQuote"', '"somethingElse"')
        snapshot = timeir.parse_homepage(make_page(flight))
        self.assertIsNone(snapshot.quote)

    def test_page_without_data(self):
        with self.assertRaises(timeir.TimeIrFormatError):
            timeir.parse_homepage("<html><body>Hello</body></html>")

    def test_missing_calendar(self):
        flight = build_flight().replace('"defaultCalendar"', '"otherCalendar"')
        with self.assertRaises(timeir.TimeIrFormatError):
            timeir.parse_homepage(make_page(flight))

    def test_changed_day_format(self):
        calendar = calendar_data()
        for day in calendar["day_list"]:
            del day["index_in_base2"]
        with self.assertRaises(timeir.TimeIrFormatError):
            timeir.parse_homepage(make_page(build_flight(json.dumps(calendar))))

    def test_incomplete_weeks(self):
        calendar = calendar_data()
        calendar["day_list"] = calendar["day_list"][:30]
        with self.assertRaises(timeir.TimeIrFormatError):
            timeir.parse_homepage(make_page(build_flight(json.dumps(calendar))))


if __name__ == "__main__":
    unittest.main()
