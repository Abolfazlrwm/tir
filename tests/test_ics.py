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


if __name__ == "__main__":
    unittest.main()
