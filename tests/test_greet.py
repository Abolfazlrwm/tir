import contextlib
import datetime
import io
import os
import re
import tempfile
import unittest
from unittest import mock

import helpers
from tir import astro, cache, config, greet, jalali, prayer, quick, timeir
from tir.style import ASCII_GLYPHS, THEME, UNICODE_GLYPHS, Painter

ANSI = re.compile(r"\033\[[0-9;]*m")
NOW = datetime.datetime(2026, 12, 31, 16, 8, 32)  # 10 Dey 1405
PLAIN = Painter(None, UNICODE_GLYPHS)


def moment(year, month, day, hour=12, minute=0):
    return datetime.datetime.combine(jalali.to_gregorian(year, month, day), datetime.time(hour, minute))


class GreetCase(unittest.TestCase):
    """A cache and settings of their own, and no background downloads."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        folders = {
            "TIR_CACHE_DIR": os.path.join(self.directory.name, "cache"),
            "TIR_CONFIG_DIR": os.path.join(self.directory.name, "config"),
        }
        environment = mock.patch.dict(os.environ, folders)
        environment.start()
        self.addCleanup(environment.stop)
        os.environ.pop("TIR_CITY", None)
        config.forget()
        self.addCleanup(config.forget)
        popen = mock.patch("subprocess.Popen")
        self.spawn = popen.start()
        self.addCleanup(popen.stop)
        self.city = prayer.find_city("gonabad")

    def save_year(self, days_ago=2):
        year = timeir.parse_year_page(helpers.year_page())
        cache.save(f"year-{year.year}", year.to_dict(), helpers.TODAY - datetime.timedelta(days=days_ago))

    def greet(self, now=NOW, **options):
        options.setdefault("width", 120)
        return greet.run(now, self.city, options.pop("paint", PLAIN), **options).split("\n")


class GreetTest(GreetCase):
    def test_without_the_calendar_of_time_ir(self):
        lines = self.greet()
        self.assertEqual(lines[0], "▌ 5-Shanbeh 10 Dey 1405 · Thursday 31 December 2026")
        self.assertEqual(lines[1], "▌ Azan-e Maghreb 16:55 in 46m · Nowruz 1406 in 80 days")
        self.assertEqual(len(lines), 2)
        self.spawn.assert_called_once()
        self.assertEqual(self.spawn.call_args.args[0][-2:], ["greet", "--refresh"])
        self.greet()
        self.spawn.assert_called_once()  # at most once a day

    def test_with_the_calendar_of_time_ir(self):
        self.save_year()
        lines = self.greet()
        self.assertEqual(lines[0], "▌ 5-Shanbeh 10 Dey 1405 · Thursday 31 December 2026 · 21 Rajab 1448")
        self.assertEqual(lines[1], "▌ Azan-e Maghreb 16:55 in 46m · Mab'ath in 6 days · Nowruz 1406 in 80 days")
        self.spawn.assert_not_called()

    def test_an_old_calendar_is_refreshed_in_the_background(self):
        self.save_year(days_ago=greet.REFRESH_AFTER_DAYS)
        self.greet()
        self.spawn.assert_called_once()

    def test_holiday_today(self):
        self.save_year()
        now = moment(1405, 10, 16)
        lines = self.greet(now=now)
        self.assertIn("4-Shanbeh 16 Dey 1405 · Mab'ath · Wednesday 6 January 2027", lines[0])
        facts = quick.load(now.date())
        self.assertEqual(facts["bar"], "holiday")

    def test_reminders(self):
        events_file = os.path.join(os.environ["TIR_CONFIG_DIR"], "events.txt")
        os.makedirs(os.path.dirname(events_file))
        with open(events_file, "w", encoding="utf-8") as stream:
            stream.write("yearly 1370/10/10 Sara\n1405/10/12 Dentist\nmonthly 20 Rent\n")
        lines = self.greet()
        self.assertEqual(lines[2], "▌ Today: Sara (35) · Dentist in 2 days")
        short = self.greet(short=True)
        self.assertEqual(short, ["▌ 5-Shanbeh 10 Dey 1405 · Azan-e Maghreb 16:55 in 46m · Today: Sara (35)"])

    def test_ramadan(self):
        self.save_year()  # in these pages, 1 Ramezan 1448 is 19 Bahman 1405
        cases = (
            (moment(1405, 11, 20, 3), "Sahar until 05:"),
            (moment(1405, 11, 20, 12), "Iftar 17:"),
            (moment(1405, 11, 18, 20), "Sahar until 05:"),  # the night before the first fast
            (moment(1405, 11, 18, 10), "Azan-e Zohr"),
        )
        for now, expected in cases:
            with self.subTest(now=now):
                self.assertTrue(self.greet(now=now)[1].startswith("▌ " + expected))

    def test_tahvil(self):
        now = moment(1405, 12, 10)
        line = self.greet(now=now)[1]
        tahvil = astro.to_minute(astro.tahvil(1406))
        left = quick.days_duration(tahvil - now)
        self.assertTrue(line.endswith(f"Tahvil-e Sal {tahvil:%H:%M} in {left}"), line)
        after = self.greet(now=tahvil + datetime.timedelta(minutes=1))[1]
        self.assertTrue(after.endswith("Sal-e no mobarak!"), after)
        first_day = self.greet(now=moment(1406, 1, 1, 10))[1]
        self.assertTrue(first_day.endswith("Sal-e no mobarak!"), first_day)
        self.assertTrue(self.greet(now=moment(1406, 1, 2, 10))[1].endswith("Nowruz 1407 in 364 days"))

    def test_special_days(self):
        self.assertEqual(greet.special_day(jalali.to_gregorian(1405, 9, 30)), "Shab-e Yalda")
        self.assertEqual(greet.chaharshanbe_suri(1405), datetime.date(2027, 3, 16))
        self.assertEqual(greet.special_day(datetime.date(2027, 3, 16)), "Chaharshanbe Suri")
        self.assertEqual(greet.special_day(NOW.date()), "")

    def test_narrow_terminals(self):
        self.save_year()
        lines = self.greet(width=60)
        self.assertEqual(lines[0], "▌ 5-Shanbeh 10 Dey 1405 · Thursday 31 December 2026")
        self.assertEqual(lines[1], "▌ Azan-e Maghreb 16:55 in 46m · Mab'ath in 6 days")
        self.assertTrue(all(len(line) < 60 for line in lines))
        self.assertEqual(self.greet(width=30)[0], "▌ 5-Shanbeh 10 Dey 1405")

    def test_colors_and_ascii(self):
        colored = self.greet(paint=Painter(THEME, UNICODE_GLYPHS))
        self.assertIn("\033[", colored[0])
        self.assertEqual([ANSI.sub("", line) for line in colored], self.greet())
        self.assertTrue(all(line.isascii() for line in self.greet(paint=Painter(None, ASCII_GLYPHS))))

    def test_once_a_day(self):
        self.assertNotEqual(self.greet(once=True), [""])
        self.assertEqual(self.greet(once=True), [""])
        self.assertNotEqual(self.greet(once=False), [""])


class QuickTest(GreetCase):
    """The quick path prints what the full program printed, until something changes."""

    def test_same_lines(self):
        self.save_year()
        city = self.city
        lines = greet.run(NOW, city, PLAIN, width=120).split("\n")
        facts = quick.load(NOW.date())
        self.assertIsNotNone(facts)
        self.assertEqual(quick.render(facts, NOW, PLAIN, width=120), lines)
        later = NOW + datetime.timedelta(minutes=30)
        self.assertEqual(
            quick.render(facts, later, PLAIN, width=120), greet.run(later, city, PLAIN, width=120).split("\n")
        )
        config.save("reminders", "3")  # a change of the settings needs new facts
        self.assertIsNone(quick.load(NOW.date()))
        self.assertIsNone(quick.load(NOW.date() + datetime.timedelta(days=1)))

    def test_main(self):
        self.assertIsNone(quick.main([]))  # nothing saved yet
        greet.run(datetime.datetime.now(), self.city, PLAIN, width=100)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(quick.main(["-C", "--ascii"]), 0)
        self.assertTrue(output.getvalue().startswith("| "))
        self.assertIsNone(quick.main(["shiraz"]))
        self.assertIsNone(quick.main(["--refresh"]))

    def test_duration(self):
        self.assertEqual(quick.days_duration(datetime.timedelta(days=2, hours=3, minutes=4)), "2d 3h 04m")
        self.assertEqual(quick.days_duration(datetime.timedelta(minutes=-5)), "0h 00m")


class PersianGreetTest(GreetCase):
    def setUp(self):
        super().setUp()
        config.save("language", "fa")

    def test_logical(self):
        self.save_year()
        lines = self.greet()
        self.assertEqual(lines[0], "▌ پنج\u200cشنبه ۱۰ دی ۱۴۰۵ · ۳۱ دسامبر ۲۰۲۶ · ۲۱ رجب ۱۴۴۸")
        self.assertEqual(
            lines[1], "▌ اذان مغرب ۱۶:۵۵، ۴۶ دقیقه دیگر · مبعث رسول اکرم (ص)، ۶ روز دیگر · ۸۰ روز تا نوروز ۱۴۰۶"
        )

    def test_right_to_left(self):
        import unicodedata

        self.save_year()
        paint = Painter(None, UNICODE_GLYPHS, "visual")
        lines = self.greet(paint=paint, width=120)
        for line in lines:
            self.assertEqual(len(line), 119)  # against the right edge, one cell away
            self.assertTrue(line.endswith(" ▐"))
        reading = unicodedata.normalize("NFKC", lines[0].rstrip()[::-1])  # the way it is read
        self.assertTrue(reading.startswith("▐ پنجشنبه "), reading)
        self.assertLess(reading.index("دی"), reading.index("دسامبر"))
        narrow = self.greet(paint=paint, width=40)
        self.assertTrue(all(len(line) <= 40 for line in narrow))

    def test_reminders_and_news(self):
        events_file = os.path.join(os.environ["TIR_CONFIG_DIR"], "events.txt")
        with open(events_file, "w", encoding="utf-8") as stream:
            stream.write("1405/10/10 Dentist 16:30\nyearly 1370/10/11 تولد سارا\n")
        lines = self.greet()
        self.assertEqual(lines[2], "▌ امروز: Dentist ۱۶:۳۰ · تولد سارا (۳۵)، فردا")
        short = self.greet(short=True)
        self.assertEqual(len(short), 1)
        self.assertIn("امروز: Dentist", short[0])

    def test_tahvil(self):
        lines = self.greet(now=moment(1405, 12, 29, 20, 0))
        self.assertIn("تحویل سال ۲۳:۵۵، ۳ ساعت و ۵۵ دقیقه دیگر", lines[1])
        self.assertIn("سال نو مبارک!", self.greet(now=moment(1405, 12, 29, 23, 56))[1])


class PoemTest(GreetCase):
    COUPLET = ("الا یا ایها الساقی ادر کاسا و ناولها", "که عشق آسان نمود اول ولی افتاد مشکل\u200cها")

    def test_poem(self):
        config.save("greeting_poem", "on")
        self.save_year(days_ago=0)
        self.greet()
        self.spawn.assert_called_once()  # no couplet yet: downloaded in the background
        cache.save("poem", {"couplet": list(self.COUPLET)}, NOW.date())
        lines = self.greet()
        self.assertEqual(lines[-1], f"▌ {self.COUPLET[0]}  ·  {self.COUPLET[1]} – حافظ")
        self.assertTrue(self.greet(width=60)[-1].startswith(f"▌ {self.COUPLET[0]} –"))  # half of it
        config.save("greeting_poem", "off")
        self.assertNotIn("حافظ", "\n".join(self.greet()))

    def test_refresh_downloads_the_couplet_of_the_day(self):
        from tir import fal, update

        config.save("greeting_poem", "on")
        ghazal = fal.Ghazal("غزل ۱", [self.COUPLET, ("یک", "دو")], "https://ganjoor.net/hafez/ghazal/sh1")
        with (
            mock.patch("tir.data.Data.prefetch"),
            mock.patch.object(fal, "fetch", return_value=ghazal),
            mock.patch.object(update, "latest", return_value="27.01.01") as latest,
        ):
            greet.refresh(NOW.date())
            greet.refresh(NOW.date())
        self.assertEqual(latest.call_count, 1)  # a new version is looked for once a week
        found = greet.saved_poem()
        self.assertEqual(found[0], NOW.date())
        self.assertIn(found[1], [list(self.COUPLET), ["یک", "دو"]])


class PromptTest(GreetCase):
    def test_prompt_text(self):
        facts = greet.build(NOW, self.city, background=False, save=False)
        self.assertEqual(quick.prompt_text(facts, NOW), "10 Dey")
        self.assertEqual(
            quick.prompt_text(facts, NOW, "{weekday} {jd} {jmonth} · {azan} {azan_time} in {azan_in}"),
            "5-Shanbeh 10 Dey · Azan-e Maghreb 16:55 in 46m",
        )
        self.assertEqual(quick.prompt_text(facts, NOW, "{jd}/{jm}", persian_digits=True), "۱۰/۱۰")
        with self.assertRaises(KeyError):
            quick.prompt_text(facts, NOW, "{nonsense}")
        with self.assertRaises(ValueError):
            quick.prompt_text(facts, NOW, "{jd")

    def test_persian_prompt(self):
        config.save("language", "fa")
        facts = greet.build(NOW, self.city, background=False, save=False)
        with mock.patch.dict(os.environ, {"TIR_PERSIAN": "logical"}):
            self.assertEqual(quick.prompt_text(facts, NOW), "۱۰ دی")
        with mock.patch.dict(os.environ, {"TIR_PERSIAN": "visual"}):
            self.assertEqual(quick.prompt_text(facts, NOW), Painter(None, None, "visual").fa("۱۰ دی"))

    def test_quick_path(self):
        now = datetime.datetime.now()
        greet.build(now, self.city, background=False)  # saves today's facts
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(quick.prompt([]), 0)
        solar = jalali.date_info(now.date())
        from tir.model import SOLAR_MONTHS

        self.assertEqual(output.getvalue().strip(), f"{solar.day} {SOLAR_MONTHS[solar.month - 1]}")
        self.assertIsNone(quick.prompt(["--print", "bash"]))  # the full program
        self.assertIsNone(quick.prompt(["{nonsense}"]))


if __name__ == "__main__":
    unittest.main()
