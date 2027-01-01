import contextlib
import datetime
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import helpers
from tir import cli, notify, style, timeir

NOW = datetime.datetime(2026, 12, 31, 16, 8, 32)


class CliTest(unittest.TestCase):
    """Runs the command with the pages of helpers instead of time.ir."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        patches = [
            mock.patch.dict(os.environ, {"TIR_CACHE_DIR": self.directory.name}),
            mock.patch.object(timeir, "fetch_snapshot", side_effect=lambda: timeir.parse_homepage(helpers.home_page())),
            mock.patch.object(timeir, "fetch_year", side_effect=lambda: timeir.parse_year_page(helpers.year_page())),
            mock.patch.object(
                timeir, "fetch_prayer_times", side_effect=lambda: timeir.parse_prayer_page(helpers.prayer_page())
            ),
            mock.patch.object(notify, "notify"),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        for name in ("NO_COLOR", "FORCE_COLOR", "TIR_CITY"):
            os.environ.pop(name, None)

    def run_tir(self, *arguments):
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            status = cli.main(list(arguments), now=NOW)
        return status, output.getvalue(), errors.getvalue()

    def test_today(self):
        status, output, errors = self.run_tir("-C")
        self.assertEqual(status, 0, errors)
        self.assertIn("Emruz:  5-Shanbeh  10      Dey(10) 1405  Zemestan", output)
        self.assertIn("Qamari: 5-Shanbeh  21    Rajab(07) 1448", output)
        self.assertIn("[10]", output)
        self.assertIn("Nowruz 1406 in 80 days", output)
        self.assertIn("Next holiday: 4-Shanbeh 16 Dey", output)
        self.assertTrue(output.rstrip().endswith("Powered by https://www.time.ir"))
        self.assertEqual(notify.notify.call_count, 2)  # the quote, and Friday tomorrow

    def test_next_azan(self):
        _, output, _ = self.run_tir("-C", "-q", "-H")
        self.assertIn("Next azan:    Azan-e Maghreb 17:20  |  in 1h 11m  |  Tehran", output)  # official
        with mock.patch.dict(os.environ, {"TIR_CITY": "gonabad"}):
            _, output, _ = self.run_tir("-C", "-q", "-H")
        self.assertIn("Next azan:    Azan-e Maghreb 16:55  |  in 46m  |  Gonabad", output)
        with mock.patch.dict(os.environ, {"TIR_CITY": "atlantis"}):
            status, output, errors = self.run_tir("-C", "-q", "-H")
        self.assertEqual(status, 0)
        self.assertIn("TIR_CITY: unknown city 'atlantis'", errors)
        self.assertIn("Tehran", output)

    def test_today_without_parts(self):
        _, output, _ = self.run_tir("-C", "-q", "-H", "-s", "-g", "-l", "-t", "-c", "-i")
        self.assertEqual(output, "")
        notify.notify.assert_not_called()

    def test_styles(self):
        for style_name, expected in (("classic", "| Shanbe ||  Yek   |"), ("compact", " Sh Ye Do Se Ch Pa Jo")):
            _, output, _ = self.run_tir("-C", "-q", "-H", "--style", style_name)
            self.assertIn(expected, output)

    def test_json_and_format(self):
        _, output, _ = self.run_tir("--json")
        data = json.loads(output)
        self.assertEqual(data["jalali"]["date"], "1405/10/10")
        self.assertEqual(data["next_holiday"]["name"], "Mab'ath")
        notify.notify.assert_not_called()
        _, output, _ = self.run_tir("-f", "{weekday_fa} {jd} {jmonth_fa}", "-p")
        self.assertEqual(output, "پنج‌شنبه ۱۰ دی\n")
        status, _, errors = self.run_tir("-f", "{nope}")
        self.assertEqual(status, 2)
        self.assertIn("unknown field", errors)

    def test_cal(self):
        _, output, _ = self.run_tir("cal", "-C", "--ascii")
        self.assertIn("Dey 1405 | December 2026 - January 2027", output)
        _, output, _ = self.run_tir("-C", "cal", "bahman", "-e")
        self.assertIn("Bahman 1405", output)
        self.assertIn("No events in this month.", output)
        _, output, _ = self.run_tir("cal", "1", "1406", "-C")
        self.assertIn("Farvardin 1406", output)
        self.assertIn("Offline calendar", output)
        for arguments, message in ((("cal", "13"), "between 1 and 12"), (("cal", "bah", "99"), "between 1210")):
            status, _, errors = self.run_tir(*arguments)
            self.assertEqual(status, 2)
            self.assertIn(message, errors)

    def test_year_and_holidays(self):
        _, output, _ = self.run_tir("year", "-C")
        self.assertIn("1405  |  365 days  |  5 official holidays", output)
        _, output, _ = self.run_tir("holidays", "-C")
        self.assertIn("Official holidays of 1405", output)
        self.assertIn("Mab'ath", output)
        _, output, _ = self.run_tir("holidays", "--fa", "-C")
        self.assertIn("مبعث رسول اکرم (ص)", output)

    def test_convert(self):
        _, output, _ = self.run_tir("convert", "1405/12/29", "-C")
        self.assertIn("Saturday 20 March 2027", output)
        self.assertIn("11 Shavval 1448", output)
        status, _, errors = self.run_tir("convert", "someday")
        self.assertEqual(status, 2)
        self.assertIn("is not a date", errors)

    def test_azan(self):
        _, output, _ = self.run_tir("azan", "-C")
        self.assertIn("Official times of time.ir.", output)
        self.assertIn("05:43", output)
        _, output, _ = self.run_tir("azan", "tabriz", "-C")
        self.assertIn("Computed locally", output)
        _, output, _ = self.run_tir("azan", "-d", "tomorrow", "-C")
        self.assertIn("Computed locally", output)  # time.ir has today only
        status, _, errors = self.run_tir("azan", "atlantis")
        self.assertEqual((status, "unknown city" in errors), (2, True))
        _, output, _ = self.run_tir("azan", "--list", "-C")
        self.assertIn("Shiraz", output)

    def test_live_once(self):
        status, output, _ = self.run_tir("live", "--once", "-C", "--ascii")
        self.assertEqual(status, 0)
        self.assertIn("5-Shanbeh 10 Dey 1405", output)
        self.assertIn("Next azan     Azan-e Maghreb 17:20", output)
        self.assertIn("Ctrl+C to quit", output)
        _, output, _ = self.run_tir("live", "mashhad", "--once", "-C")
        self.assertIn("Mashhad", output)

    def test_holidays_ics(self):
        _, output, _ = self.run_tir("holidays", "--ics")
        self.assertTrue(output.startswith("BEGIN:VCALENDAR\n"))
        self.assertEqual(output.count("BEGIN:VEVENT"), 5)
        target = os.path.join(self.directory.name, "holidays.ics")
        _, output, _ = self.run_tir("holidays", "--ics", target)
        self.assertIn("Wrote the 5 official holidays of 1405", output)
        with open(target, "rb") as stream:
            content = stream.read()
        self.assertTrue(content.startswith(b"BEGIN:VCALENDAR\r\n"))
        self.assertIn(b"SUMMARY:Mab'ath", content)

    def test_offline(self):
        _, output, errors = self.run_tir("-o", "-C", "-q", "-H")
        self.assertIn("Offline calendar", output)
        self.assertEqual(errors, "")
        timeir.fetch_snapshot.assert_not_called()

    def test_unreachable(self):
        with (
            mock.patch.object(timeir, "fetch_snapshot", side_effect=timeir.TimeIrUnavailable("down")),
            mock.patch.object(timeir, "fetch_year", side_effect=timeir.TimeIrUnavailable("down")),
        ):
            status, output, errors = self.run_tir("-C", "-q", "-H")
        self.assertEqual(status, 0)
        self.assertIn("Offline calendar", output)
        self.assertEqual(errors.count("not reachable"), 1)

    def test_notification_failure_is_a_warning(self):
        notify.notify.side_effect = notify.NotificationError("no notifier")
        status, _, errors = self.run_tir("-C")
        self.assertEqual(status, 0)
        self.assertIn("Notification skipped: no notifier", errors)

    def test_about(self):
        status, output, _ = self.run_tir("-a")
        self.assertEqual(status, 0)
        self.assertIn("Pouriya Jahanbakhsh", output)


class ColorsTest(unittest.TestCase):
    def test_environment(self):
        with mock.patch.dict(os.environ, {"NO_COLOR": "1", "FORCE_COLOR": "1"}):
            self.assertFalse(style.use_colors(True))
        with mock.patch.dict(os.environ, {"FORCE_COLOR": "1"}):
            os.environ.pop("NO_COLOR", None)
            self.assertTrue(style.use_colors(True, io.StringIO()))
            self.assertFalse(style.use_colors(False))
        with mock.patch.dict(os.environ, {}):
            os.environ.pop("NO_COLOR", None)
            os.environ.pop("FORCE_COLOR", None)
            self.assertFalse(style.use_colors(True, io.StringIO()))  # not a terminal

    def test_unicode(self):
        utf8 = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        latin = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
        self.assertTrue(style.supports_unicode(utf8))
        self.assertFalse(style.supports_unicode(latin))
        self.assertFalse(style.painter(False, True, latin).unicode)
        self.assertTrue(style.painter(False, True, utf8).unicode)
        self.assertFalse(style.painter(False, False, utf8).unicode)


if __name__ == "__main__":
    unittest.main()
