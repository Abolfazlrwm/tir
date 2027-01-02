import datetime
import unittest

import helpers
from tir import holidays, ics, timeir

STAMP = datetime.datetime(2027, 1, 1, 3, 30, tzinfo=datetime.timezone.utc)


class TextTest(unittest.TestCase):
    def test_escape(self):
        self.assertEqual(ics.escape("a,b;c\\d\ne"), "a\\,b\\;c\\\\d\\ne")

    def test_fold(self):
        for line in ("x" * 200, "DESCRIPTION:" + "عید سعید فطر " * 12):
            parts = ics.fold(line)
            self.assertTrue(all(len(part.encode("utf-8")) <= 75 for part in parts))
            self.assertTrue(all(part.startswith(" ") for part in parts[1:]))
            self.assertEqual(parts[0] + "".join(part[1:] for part in parts[1:]), line)
        self.assertEqual(ics.fold("short"), ["short"])


class CalendarTest(unittest.TestCase):
    def setUp(self):
        year = timeir.parse_year_page(helpers.year_page())
        self.holidays = holidays.official_holidays(year)
        self.document = ics.calendar(self.holidays, 1405, stamp=STAMP)

    def test_structure(self):
        lines = self.document.split("\r\n")
        self.assertEqual(lines[0], "BEGIN:VCALENDAR")
        self.assertEqual(lines[-2], "END:VCALENDAR")
        self.assertEqual(lines[-1], "")  # every line ends with CRLF
        self.assertEqual(self.document.count("BEGIN:VEVENT"), len(self.holidays))
        self.assertEqual(self.document.count("END:VEVENT"), len(self.holidays))
        self.assertNotIn("\n", self.document.replace("\r\n", ""))

    def test_events(self):
        self.assertIn("DTSTART;VALUE=DATE:20270106\r\nDTEND;VALUE=DATE:20270107\r\nSUMMARY:Mab'ath\r\n", self.document)
        self.assertIn("UID:tir-1405-10-16@abolfazlrwm.github.io", self.document)
        self.assertIn("DTSTAMP:20270101T033000Z", self.document)
        uids = [line for line in self.document.split("\r\n") if line.startswith("UID:")]
        self.assertEqual(len(uids), len(set(uids)))

    def test_persian(self):
        document = ics.calendar(self.holidays, 1405, persian=True, stamp=STAMP)
        self.assertIn("X-WR-CALNAME:تعطیلات رسمی 1405", document)
        self.assertIn("SUMMARY:مبعث رسول اکرم (ص)", document)


CALENDAR = """BEGIN:VCALENDAR\r
VERSION:2.0\r
BEGIN:VEVENT\r
SUMMARY:Sara's birth\r
 day\r
DTSTART;VALUE=DATE:19910803\r
RRULE:FREQ=YEARLY\r
BEGIN:VALARM\r
ACTION:DISPLAY\r
SUMMARY:not the title\r
END:VALARM\r
END:VEVENT\r
BEGIN:VEVENT\r
SUMMARY:Flight to Rome\\, gate B\r
DTSTART:20270214T130000Z\r
END:VEVENT\r
BEGIN:VEVENT\r
SUMMARY:Rent\r
DTSTART;VALUE=DATE:20270101\r
RRULE:FREQ=MONTHLY;BYMONTHDAY=1\r
END:VEVENT\r
BEGIN:VEVENT\r
SUMMARY:Old meeting\r
DTSTART;TZID=Asia/Tehran:20261201T100000\r
END:VEVENT\r
BEGIN:VEVENT\r
SUMMARY:Moved occurrence\r
DTSTART:20270110T100000Z\r
RECURRENCE-ID:20270109T100000Z\r
END:VEVENT\r
BEGIN:VEVENT\r
SUMMARY:Cancelled\r
DTSTART;VALUE=DATE:20270301\r
STATUS:CANCELLED\r
END:VEVENT\r
BEGIN:VEVENT\r
SUMMARY:Mother's Day\r
DTSTART;VALUE=DATE:20270509\r
RRULE:FREQ=YEARLY;BYMONTH=5;BYDAY=2SU\r
END:VEVENT\r
END:VCALENDAR\r
"""


class ReadTest(unittest.TestCase):
    def test_parse(self):
        found = ics.parse(CALENDAR)
        self.assertEqual(
            [(item.summary, item.date.isoformat(), item.time, item.repeat) for item in found],
            [
                ("Sara's birthday", "1991-08-03", "", "yearly"),
                ("Flight to Rome, gate B", "2027-02-14", "16:30", ""),  # 13:00 UTC in Iran time
                ("Rent", "2027-01-01", "", "monthly"),
                ("Old meeting", "2026-12-01", "10:00", ""),
                ("Mother's Day", "2027-05-09", "", "other"),
            ],
        )
        self.assertEqual(ics.parse("not a calendar"), [])

    def test_from_calendar(self):
        from tir import events

        today = datetime.date(2027, 1, 2)
        existing = [events.parse_line("yearly g:08/03 Sara's birthday")]
        found, skipped = events.from_calendar(ics.parse(CALENDAR), today, existing)
        self.assertEqual([reminder.line() for reminder in found], ["1405/11/25 Flight to Rome, gate B 16:30"])
        self.assertEqual(skipped, {"past": 1, "repeating": 2, "known": 1})
        again, _ = events.from_calendar(ics.parse(CALENDAR), today)
        self.assertEqual(again[0].line(), "yearly g:08-03 Sara's birthday")


if __name__ == "__main__":
    unittest.main()
