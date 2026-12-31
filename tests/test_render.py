import datetime
import re
import unittest

from tir import jalali
from tir.model import Event
from tir.render import CALENDAR_WIDTH, THEME, Painter, render

NOW = datetime.datetime(2026, 12, 31, 16, 8, 32)
ANSI = re.compile(r"\033\[[0-9;]*m")


def snapshot():
    return jalali.offline_snapshot(NOW.date())


class RenderTest(unittest.TestCase):
    def test_plain_output(self):
        output = render(snapshot(), NOW, Painter(None))
        lines = output.splitlines()
        self.assertEqual(lines[0], "Emruz: 5-Shanbeh  10      Dey(10) 1405  Zemestan")
        self.assertEqual(lines[1], "Today: Thursday   31 December(12) 2026  Winter")
        self.assertEqual(lines[2], "System time: 16:08:32")
        self.assertNotIn("\033[", output)
        self.assertIn("|  [10]  |", output)  # today
        self.assertIn("Dey 1405  |  December 2026 - January 2027", output)
        calendar_rows = [line for line in lines if line.startswith(("|", " ___"))]
        self.assertEqual(len(calendar_rows), 2 + 5 * 5)
        for line in calendar_rows:
            self.assertEqual(len(line), CALENDAR_WIDTH)

    def test_colored_output_has_the_same_text(self):
        plain = [line for line in render(snapshot(), NOW, Painter(None)).splitlines() if " = today" not in line]
        colored = render(snapshot(), NOW, Painter(THEME)).splitlines()
        self.assertIn("\033[", "\n".join(colored))
        self.assertEqual(len(plain), len(colored))
        for plain_line, colored_line in zip(plain, colored):
            stripped = ANSI.sub("", colored_line)
            if "[10]" in plain_line or "*" in plain_line:
                continue  # markers that replace colors in plain output
            self.assertEqual(stripped, plain_line)

    def test_hijri_line(self):
        data = snapshot()
        hijri = type(data.solar)(1448, 7, 21, data.solar.weekday)
        data = type(data)(**dict(data.__dict__, hijri=hijri))
        lines = render(data, NOW, Painter(None)).splitlines()
        self.assertEqual(lines[2], "Qamari: 5-Shanbeh  21    Rajab(07) 1448")
        self.assertEqual(lines[0], "Emruz:  5-Shanbeh  10      Dey(10) 1405  Zemestan")
        lines = render(data, NOW, Painter(None), hijri=False).splitlines()
        self.assertFalse(any(line.startswith("Qamari") for line in lines))

    def test_parts_can_be_turned_off(self):
        output = render(snapshot(), NOW, Painter(None), solar=False, gregorian=False, time=False)
        self.assertTrue(output.splitlines()[0].strip().startswith("Dey 1405"))
        self.assertEqual(
            render(snapshot(), NOW, Painter(None), solar=False, gregorian=False, hijri=False, time=False, calendar=False),
            "",
        )

    def test_events_of_today(self):
        data = snapshot()
        self.assertIn("No events for today.", render(data, NOW, Painter(None), events=True))
        events = [Event(10, 10, "First"), Event(10, 10, "Second", is_holiday=True), Event(10, 11, "Other")]
        data = type(data)(**dict(data.__dict__, events=events))
        output = render(data, NOW, Painter(None), calendar=False, events=True)
        self.assertIn("  - First", output)
        self.assertIn("  * Second [holiday]", output)
        self.assertNotIn("Other", output)

    def test_footer(self):
        self.assertIn("Offline calendar", render(snapshot(), NOW, Painter(None)))
        data = type(snapshot())(**dict(snapshot().__dict__, source="time.ir"))
        self.assertTrue(render(data, NOW, Painter(None)).endswith("Powered by https://www.time.ir"))


if __name__ == "__main__":
    unittest.main()
