import datetime
import os
import tempfile
import unittest
from unittest import mock

from tir import config, events, jalali

TODAY = datetime.date(2026, 12, 31)  # 10 Dey 1405


class ParseTest(unittest.TestCase):
    def test_forms(self):
        cases = {
            "1405/11/03 Dentist at 16:30": ("Dentist at 16:30", "once", False, 11, 3, 1405),
            "2027-02-14 Flight": ("Flight", "once", True, 2, 14, 2027),
            "yearly 05/12 Sara": ("Sara", "yearly", False, 5, 12, None),
            "05/12 Sara": ("Sara", "yearly", False, 5, 12, None),
            "yearly 1370/05/12 Ali": ("Ali", "yearly", False, 5, 12, 1370),
            "monthly 1 Rent": ("Rent", "monthly", False, 0, 1, None),
            "yearly g:12/25 Christmas": ("Christmas", "yearly", True, 12, 25, None),
            "Monthly g:5 Salary": ("Salary", "monthly", True, 0, 5, None),
            "۱۴۰۵/۱۱/۰۳ دندانپزشکی": ("دندانپزشکی", "once", False, 11, 3, 1405),
        }
        for line, expected in cases.items():
            with self.subTest(line=line):
                reminder = events.parse_line(line)
                found = (
                    reminder.title,
                    reminder.repeat,
                    reminder.gregorian,
                    reminder.month,
                    reminder.day,
                    reminder.year,
                )
                self.assertEqual(found, expected)
                self.assertEqual(events.parse_line(reminder.line()), reminder)

    def test_mistakes(self):
        for line in (
            "Dentist",
            "1405/11/03",
            "1405/13/01 Wrong month",
            "1405/12/30 Not a leap year",
            "07/31 No 31 Mehr",
            "15 Day alone",
            "once 05/12 Needs a year",
            "monthly 05/12 Needs a day",
            "g:1405/11/03 Jalali year",
            "monthly 32 Too far",
        ):
            with self.subTest(line=line), self.assertRaises(ValueError):
                events.parse_line(line)


class DatesTest(unittest.TestCase):
    def dates(self, line, start=TODAY, days=800):
        return list(events.parse_line(line).dates(start, start + datetime.timedelta(days=days)))

    def test_yearly(self):
        found = self.dates("yearly 10/10 Today")
        self.assertEqual(found[:2], [TODAY, jalali.to_gregorian(1406, 10, 10)])
        self.assertEqual(self.dates("yearly 10/09 Yesterday")[0], jalali.to_gregorian(1406, 10, 9))

    def test_end_of_esfand_and_of_months(self):
        # 1405 is not a leap year: 30 Esfand falls on 29 Esfand.
        self.assertEqual(self.dates("yearly 12/30 Last day")[0], jalali.to_gregorian(1405, 12, 29))
        monthly = self.dates("monthly 31 Bills", days=70)
        self.assertEqual(monthly, [jalali.to_gregorian(1405, 10, 30), jalali.to_gregorian(1405, 11, 30)])
        self.assertEqual(self.dates("yearly 2024-02-29 Leap")[0], datetime.date(2027, 2, 28))

    def test_first_year_and_count(self):
        reminder = events.parse_line("yearly 1406/10/10 Later")
        self.assertEqual(reminder.next_date(TODAY), jalali.to_gregorian(1406, 10, 10))
        birthday = events.parse_line("yearly 1370/05/12 Sara")
        date = birthday.next_date(TODAY)
        self.assertEqual(birthday.label(date), "Sara (36)")
        self.assertEqual(events.parse_line("yearly 2000-01-05 Party").label(datetime.date(2027, 1, 5)), "Party (27)")

    def test_once(self):
        self.assertEqual(self.dates("1405/10/12 Dentist"), [jalali.to_gregorian(1405, 10, 12)])
        self.assertEqual(self.dates("1405/10/01 Past"), [])
        far = events.parse_line("1420/01/01 Far away")
        self.assertEqual(far.next_date(TODAY), jalali.to_gregorian(1420, 1, 1))
        self.assertIsNone(events.parse_line("1400/01/01 Past").next_date(TODAY))

    def test_upcoming(self):
        reminders = [events.parse_line(line) for line in ("monthly 15 Rent", "yearly 10/10 Today", "1405/10/12 Soon")]
        found = events.upcoming(reminders, TODAY, 7)
        self.assertEqual([reminder.title for _, reminder in found], ["Today", "Soon", "Rent"])
        self.assertEqual(events.upcoming(reminders, TODAY, 0), [(TODAY, reminders[1])])


class FileTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        environment = mock.patch.dict(os.environ, {"TIR_CONFIG_DIR": self.directory.name})
        environment.start()
        self.addCleanup(environment.stop)
        config.forget()

    def test_add_load_remove(self):
        path = events.add(events.parse_line("yearly 05/12 Sara"))
        events.add(events.parse_line("1405/11/03 Dentist"))
        events.add(events.parse_line("monthly 1 Rent"))
        self.assertEqual(path, events.events_file())
        content = path.read_text(encoding="utf-8")
        self.assertTrue(content.startswith("# Events of tir"))
        with path.open("a", encoding="utf-8") as stream:
            stream.write("\nnot an event\n")
        reminders, problems = events.load()
        self.assertEqual([reminder.title for reminder in reminders], ["Sara", "Dentist", "Rent"])
        self.assertEqual(len(problems), 1)
        self.assertIn("line", problems[0])
        self.assertEqual(events.remove("dent").title, "Dentist")
        self.assertEqual(events.remove("2").title, "Rent")
        with self.assertRaises(LookupError):
            events.remove("9")
        with self.assertRaises(LookupError):
            events.remove("nobody")
        events.add(events.parse_line("yearly 06/01 Sara's party"))
        with self.assertRaises(LookupError):
            events.remove("sara")

    def test_missing_file(self):
        self.assertEqual(events.load(), ([], []))


if __name__ == "__main__":
    unittest.main()
