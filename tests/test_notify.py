import base64
import dataclasses
import datetime
import unittest

from tir import jalali, notify
from tir.model import Quote


def snapshot_for(date, **changes):
    return dataclasses.replace(jalali.offline_snapshot(date), **changes)


class HolidayNotificationTest(unittest.TestCase):
    def test_tomorrow_is_friday(self):
        title, text = notify.holiday_notification(snapshot_for(datetime.date(2026, 12, 31)))
        self.assertEqual((title, text), ("time.ir", "فردا تعطیل است"))

    def test_day_after_tomorrow(self):
        _, text = notify.holiday_notification(snapshot_for(datetime.date(2026, 12, 30)))
        self.assertEqual(text, "پس فردا تعطیل است")

    def test_no_holiday(self):
        self.assertIsNone(notify.holiday_notification(snapshot_for(datetime.date(2026, 12, 27))))

    def test_two_holidays_with_their_titles(self):
        # 2 Farvardin 1406: 3 and 4 Farvardin are Nowruz holidays.
        _, text = notify.holiday_notification(snapshot_for(datetime.date(2027, 3, 22)))
        self.assertEqual(text.splitlines(), ["فردا و پس فردا تعطیل هستند", "عید نوروز", "عید نوروز"])

    def test_today_is_the_last_day_of_the_grid(self):
        data = jalali.offline_snapshot(datetime.date(2027, 1, 1))  # a Friday
        days = data.calendar.days
        last = next(index for index, day in enumerate(days) if day.is_today)
        calendar = dataclasses.replace(data.calendar, days=days[: last + 1])
        self.assertIsNone(notify.holiday_notification(dataclasses.replace(data, calendar=calendar)))


class QuoteNotificationTest(unittest.TestCase):
    def test_quote(self):
        data = snapshot_for(datetime.date(2026, 12, 31), quote=Quote("Text", "Author"))
        self.assertEqual(notify.quote_notification(data), ("time.ir - Author", "Text"))
        data = snapshot_for(datetime.date(2026, 12, 31), quote=Quote("Text", ""))
        self.assertEqual(notify.quote_notification(data), ("time.ir", "Text"))
        self.assertIsNone(notify.quote_notification(snapshot_for(datetime.date(2026, 12, 31))))

    def test_display_time(self):
        self.assertEqual(notify.display_time_ms("short"), 5000)
        self.assertEqual(notify.display_time_ms("word " * 200), 20000)


class WindowsToastTest(unittest.TestCase):
    def test_quotes_cannot_break_the_powershell_string(self):
        script = notify.windows_toast_script("It's <b>", 'say \u2019hi\u2018 & "bye"')
        load_line = next(line for line in script.splitlines() if "LoadXml" in line)
        xml = load_line[len("$document.LoadXml('") : -len("')")]
        for character in ("'", "\u2018", "\u2019", "<b>"):
            self.assertNotIn(character, xml)
        self.assertIn("It&apos;s &lt;b&gt;", xml)
        self.assertIn("&amp;", xml)

    def test_command_is_encoded_utf16(self):
        command = notify.windows_toast_command("time.ir", "فردا تعطیل است")
        self.assertEqual(command[:4], ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand"])
        self.assertIn("فردا تعطیل است", base64.b64decode(command[4]).decode("utf-16-le"))


if __name__ == "__main__":
    unittest.main()
