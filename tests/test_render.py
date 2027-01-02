import dataclasses
import datetime
import re
import unittest

import helpers
from tir import holidays, jalali, prayer, render, timeir
from tir.model import DateInfo, Event
from tir.style import ASCII_GLYPHS, THEME, UNICODE_GLYPHS, Painter

NOW = datetime.datetime(2026, 12, 31, 16, 8, 32)
TODAY = NOW.date()
ANSI = re.compile(r"\033\[[0-9;]*m")
PLAIN = Painter(None, ASCII_GLYPHS)
PLAIN_UNICODE = Painter(None, UNICODE_GLYPHS)
COLORED = Painter(THEME, UNICODE_GLYPHS)


def snapshot(**changes):
    return dataclasses.replace(jalali.offline_snapshot(TODAY), **changes)


class DateLinesTest(unittest.TestCase):
    def test_offline(self):
        lines = render.date_lines(snapshot(), PLAIN)
        self.assertEqual(
            lines,
            [
                "Emruz: 5-Shanbeh  10      Dey(10) 1405  Zemestan",
                "Today: Thursday   31 December(12) 2026  Winter",
            ],
        )

    def test_with_hijri(self):
        lines = render.date_lines(snapshot(hijri=DateInfo(1448, 7, 21, 5)), PLAIN)
        self.assertEqual(lines[0], "Emruz:  5-Shanbeh  10      Dey(10) 1405  Zemestan")
        self.assertEqual(lines[2], "Qamari: 5-Shanbeh  21    Rajab(07) 1448")
        self.assertEqual(len(render.date_lines(snapshot(), PLAIN, solar=False, gregorian=False)), 0)

    def test_colors_do_not_change_the_text(self):
        data = snapshot(hijri=DateInfo(1448, 7, 21, 5))
        plain = render.date_lines(data, PLAIN)
        colored = [ANSI.sub("", line) for line in render.date_lines(data, COLORED)]
        self.assertEqual(plain, colored)


class CalendarTest(unittest.TestCase):
    def test_modern(self):
        calendar = timeir.parse_homepage(helpers.home_page()).calendar
        lines = render.modern_calendar(calendar, PLAIN_UNICODE)
        self.assertEqual(lines[0].strip(), "Dey 1405 · December 2026 – January 2027 · Rajab 1448")
        self.assertTrue(lines[1].startswith("╭") and lines[-2].startswith("╰"))
        grid = lines[1:-1]
        self.assertEqual({len(line) for line in grid}, {render.CALENDAR_WIDTH})
        self.assertIn("│  [10]  │", lines[7])  # today
        self.assertIn("│   *2*  │", lines[4])  # holiday
        self.assertIn("│ 12  22 │", lines[5])  # Hijri and Gregorian days
        self.assertEqual(lines[-1], "[10] = today, *10* = official holiday")

    def test_modern_colored_has_the_same_grid(self):
        calendar = jalali.month_calendar(1405, 10, TODAY)
        colored = [ANSI.sub("", line) for line in render.modern_calendar(calendar, COLORED)]
        plain = render.modern_calendar(calendar, PLAIN_UNICODE)[:-1]
        self.assertEqual(len(colored), len(plain))
        for colored_line, plain_line in zip(colored, plain, strict=True):
            if "[" not in plain_line and "*" not in plain_line:
                self.assertEqual(colored_line, plain_line)

    def test_ascii(self):
        lines = render.modern_calendar(jalali.month_calendar(1405, 10, TODAY), PLAIN)
        self.assertTrue(all(line.isascii() for line in lines))
        self.assertEqual(lines[1], "+" + "+".join(["--------"] * 7) + "+")

    def test_classic(self):
        lines = render.classic_calendar(jalali.month_calendar(1405, 10, TODAY), PLAIN)
        self.assertEqual(lines[2], "| Shanbe ||  Yek   ||   Do   ||   Se   || Chahar ||  Panj  || Jom'eh |")
        self.assertIn("|  [10]  |", "\n".join(lines))
        self.assertEqual({len(line) for line in lines[1:-1]}, {render.CLASSIC_WIDTH})

    def test_compact_and_year(self):
        lines = render.month_view(jalali.month_calendar(1405, 10, TODAY), PLAIN, "compact")
        self.assertEqual(lines[1], " Sh Ye Do Se Ch Pa Jo")
        self.assertEqual(lines[2], "           1  2  3  4")
        self.assertEqual(lines[3], "  5  6  7  8  9>10 11")
        year = render.year_view(timeir.parse_year_page(helpers.year_page()), PLAIN)
        self.assertIn("1405  |  365 days  |  5 official holidays", year[0])
        self.assertTrue(year[4].startswith(" *1 *2  3  4  5  6  7"))
        self.assertTrue(max(len(line) for line in year) <= 3 * render.COMPACT_WIDTH + 2 * render.YEAR_GAP)


class InfoTest(unittest.TestCase):
    def test_progress(self):
        line = render.progress_line(TODAY, PLAIN, width=20)
        self.assertEqual(line, "1405 ################----  78%  |  Nowruz 1406 in 80 days")

    def test_next_holiday(self):
        holiday = holidays.Holiday(1405, 10, 16, ["مبعث رسول اکرم (ص)"])
        line = render.holiday_line(holiday, TODAY, PLAIN_UNICODE)
        self.assertEqual(line, "Next holiday: 4-Shanbeh 16 Dey  ·  Mab'ath  ·  in 6 days")
        self.assertEqual(render.holiday_line(None, TODAY, PLAIN), "")

    def test_next_azan(self):
        moment = datetime.datetime(2026, 12, 31, 17, 20)
        line = render.azan_line("maghrib", moment, "Tehran", NOW, PLAIN_UNICODE)
        self.assertEqual(line, "Next azan:    Azan-e Maghreb 17:20  ·  in 1h 11m  ·  Tehran")

    def test_duration(self):
        self.assertEqual(render.duration(datetime.timedelta(hours=4, minutes=5, seconds=9)), "4h 05m")
        self.assertEqual(render.duration(datetime.timedelta(minutes=5, seconds=9), seconds=True), "5m 09s")
        self.assertEqual(render.duration(datetime.timedelta(seconds=-3)), "0m")

    def test_relative_days(self):
        self.assertEqual(
            [render.relative_days(days) for days in (-3, -1, 0, 1, 5)],
            ["3 days ago", "yesterday", "today", "tomorrow", "in 5 days"],
        )

    def test_events(self):
        events = [Event(10, 10, "First"), Event(10, 10, "Second", is_holiday=True)]
        self.assertEqual(render.event_lines(events, PLAIN), ["  - First", "  * Second [holiday]"])
        self.assertEqual(render.event_lines([], PLAIN), ["No events for today."])


class ListsTest(unittest.TestCase):
    def test_holidays(self):
        year = timeir.parse_year_page(helpers.year_page())
        lines = render.holidays_view(year, holidays.official_holidays(year), TODAY, PLAIN)
        self.assertIn("5 days, 2 to come", lines[0])
        self.assertIn("passed", lines[2])
        self.assertTrue(lines[5].endswith("in 6 days    Mab'ath"))

    def test_convert(self):
        year = timeir.parse_year_page(helpers.year_page())
        lines = render.convert_view(datetime.date(2027, 3, 20), TODAY, year, PLAIN, events=True)
        self.assertEqual(lines[0], "Jalali    Shanbeh 29 Esfand 1405")
        self.assertEqual(lines[1], "Gregorian Saturday 20 March 2027")
        self.assertEqual(lines[2], "Hijri     11 Shavval 1448")
        self.assertEqual(lines[3], "Day       365 of 365  |  in 79 days")
        self.assertEqual(lines[4], "Holiday   Oil Nationalization Day")
        friday = render.convert_view(datetime.date(2027, 1, 1), TODAY, None, PLAIN)
        self.assertIn("unknown", friday[2])
        self.assertEqual(friday[-1], "Weekend   Jom'eh (Friday)")

    def test_prayer_times(self):
        times = prayer.compute(prayer.find_city("shiraz"), TODAY)
        lines = render.prayer_view(times, NOW, PLAIN)
        self.assertIn("Shiraz", lines[0])
        self.assertEqual(len(lines), 2 + 6 + 2)
        self.assertIn("-> next", lines[5])  # sunset comes next at 16:08
        persian = render.prayer_view(times, NOW, PLAIN, persian=True)
        self.assertIn("اذان صبح", persian[2])

    def test_cities(self):
        lines = render.cities_view(PLAIN)
        self.assertEqual(len(lines), 1 + -(-len(render.prayer.CITIES) // 3) + 2)
        self.assertIn("Bandar Abbas (bandar-abbas)", "\n".join(lines))
        self.assertIn("NAME@LATITUDE,LONGITUDE", lines[-1])


if __name__ == "__main__":
    unittest.main()
