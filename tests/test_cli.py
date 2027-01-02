import contextlib
import datetime
import io
import json
import os
import pathlib
import tempfile
import unittest
from unittest import mock

import helpers
from tir import __version__, cli, completion, config, fal, notify, shells, style, timeir, update

NOW = datetime.datetime(2026, 12, 31, 16, 8, 32)


class CliTest(unittest.TestCase):
    """Runs the command with the pages of helpers instead of time.ir."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        folders = {
            "TIR_CACHE_DIR": os.path.join(self.directory.name, "cache"),
            "TIR_CONFIG_DIR": os.path.join(self.directory.name, "config"),
            "XDG_CONFIG_HOME": os.path.join(self.directory.name, "xdg"),  # the completion of fish
        }
        patches = [
            mock.patch.dict(os.environ, folders),
            mock.patch.object(timeir, "fetch_snapshot", side_effect=lambda: timeir.parse_homepage(helpers.home_page())),
            mock.patch.object(timeir, "fetch_year", side_effect=lambda: timeir.parse_year_page(helpers.year_page())),
            mock.patch.object(
                timeir, "fetch_prayer_times", side_effect=lambda: timeir.parse_prayer_page(helpers.prayer_page())
            ),
            mock.patch.object(notify, "notify"),
            mock.patch("subprocess.Popen"),  # no downloads in the background
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        for name in ("NO_COLOR", "FORCE_COLOR", "TIR_CITY", "COLUMNS", "TIR_PERSIAN"):
            os.environ.pop(name, None)
        config.forget()
        self.addCleanup(config.forget)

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

    def test_greet(self):
        status, output, _ = self.run_tir("greet", "-C")
        self.assertEqual(status, 0)
        self.assertEqual(output.splitlines()[0], "| 5-Shanbeh 10 Dey 1405 | Thursday 31 December 2026")
        _, output, _ = self.run_tir("greet", "shiraz", "--short", "-C", "--ascii")
        self.assertTrue(output.startswith("| 5-Shanbeh 10 Dey 1405 | Azan-e Maghreb"))
        status, _, errors = self.run_tir("greet", "atlantis")
        self.assertEqual((status, "unknown city" in errors), (2, True))

    def test_setup(self):
        folder = pathlib.Path(self.directory.name)
        targets = [shells.Target("bash", folder / ".bashrc"), shells.Target("fish", folder / "conf.d" / "tir.fish")]
        with (
            mock.patch.object(shells, "detect", return_value=targets),
            mock.patch.object(shells, "startup_file", side_effect=lambda shell: folder / f"{shell}.rc"),
            mock.patch.object(shells, "execution_policy", return_value=None),
        ):
            status, output, errors = self.run_tir("setup", "-C")
            self.assertEqual(status, 0, errors)
            self.assertIn("tir will greet you in every new terminal", output)
            self.assertIn("(added)", output)
            self.assertIn("| 5-Shanbeh 10 Dey 1405", output)  # a preview
            self.assertIn(shells.BEGIN, (folder / ".bashrc").read_text(encoding="utf-8"))
            self.assertTrue((folder / "conf.d" / "tir.fish").exists())
            for shell in ("bash", "fish"):  # Tab completion
                self.assertIn("nowruz", completion.file(shell).read_text(encoding="utf-8"))
            self.assertIn(str(completion.file("bash")), (folder / ".bashrc").read_text(encoding="utf-8"))
            _, output, _ = self.run_tir("setup", "-C")
            self.assertIn("(unchanged)", output)
            _, output, _ = self.run_tir("setup", "--status", "-C")
            self.assertIn("bash", output)
            _, output, _ = self.run_tir("setup", "--remove", "-C")
            self.assertIn("(removed)", output)
            self.assertFalse((folder / ".bashrc").exists())
            self.assertFalse(completion.file("bash").exists() or completion.file("fish").exists())
        _, output, _ = self.run_tir("setup", "--print", "zsh", "-C")
        self.assertIn("# zsh", output)
        self.assertIn(str(completion.file("zsh")), output)
        self.assertIn(shells.END, output)
        status, _, errors = self.run_tir("setup", "tcsh")
        self.assertEqual((status, "unknown shell" in errors), (2, True))

    def test_events(self):
        status, output, _ = self.run_tir("events", "-C")
        self.assertEqual(status, 0)
        self.assertIn("No events yet", output)
        _, output, _ = self.run_tir("events", "add", "1370/10/10", "Sara's", "birthday", "--yearly")
        self.assertIn("yearly 1370/10/10 Sara's birthday; next: 5-Shanbeh 10 Dey 1405 (today)", output)
        self.run_tir("events", "add", "tomorrow", "Dentist")
        self.run_tir("events", "add", "5", "Rent", "--monthly")
        self.run_tir("events", "add", "12/25", "Christmas", "--gregorian")
        status, _, errors = self.run_tir("events", "add", "1405/13/01", "Wrong")
        self.assertEqual((status, "month must be 1-12" in errors), (2, True))
        _, output, _ = self.run_tir("events", "-C")
        lines = output.splitlines()
        self.assertIn("today", lines[2])
        self.assertIn("Sara's birthday (35)", lines[2])
        self.assertIn("Dentist", lines[3])
        _, output, _ = self.run_tir("-C", "-q", "-H")
        self.assertIn("Reminders:    Sara's birthday (35) today  |  Dentist tomorrow", output)
        _, output, _ = self.run_tir("--json")
        self.assertEqual(json.loads(output)["reminders"][0]["title"], "Sara's birthday (35)")
        _, output, _ = self.run_tir("events", "--ics")
        self.assertTrue(output.startswith("BEGIN:VCALENDAR"))
        self.assertIn("SUMMARY:Dentist", output)
        _, output, _ = self.run_tir("events", "remove", "dentist")
        self.assertEqual(output.strip(), "Removed: 1405/10/11 Dentist")
        _, output, _ = self.run_tir("events", "--path")
        self.assertTrue(output.strip().endswith("events.txt"))

    def test_until(self):
        status, output, _ = self.run_tir("until", "nowruz", "-C")
        self.assertEqual(status, 0)
        self.assertIn("Nowruz 1406", output)
        self.assertIn("in 80 days  |  11 weeks and 3 days", output)
        self.assertIn("Tahvil-e Sal  Shanbeh 29 Esfand 1405, 23:55 Tehran time", output)
        self.assertIn("Working days", output)
        _, output, _ = self.run_tir("until", "yalda", "-C")
        self.assertIn("Shab-e Yalda 1406", output)
        _, output, _ = self.run_tir("until", "1405/10/17", "-C")
        self.assertIn("in 7 days  |  1 week", output)
        self.assertIn("Working days  5 ", output)  # without a Friday and Mab'ath
        self.run_tir("events", "add", "1405/11/01", "Exam")
        _, output, _ = self.run_tir("until", "exam", "-C")
        self.assertIn("Exam", output)
        status, _, errors = self.run_tir("until", "someday")
        self.assertEqual((status, "is not a date" in errors), (2, True))

    def test_age_and_nowruz(self):
        _, output, _ = self.run_tir("age", "1370/05/12", "-C")
        self.assertIn("35 years, 4 months and 28 days", output)
        self.assertIn("turns 36", output)
        status, _, errors = self.run_tir("age", "1410/01/01")
        self.assertEqual((status, "in the future" in errors), (2, True))
        _, output, _ = self.run_tir("nowruz", "-C")
        self.assertIn("Tahvil-e Sal  Shanbeh 29 Esfand 1405, 23:55 Tehran time  |  20 March 2027, 20:25 UTC", output)
        self.assertIn("in 79 days 7 hours 46 minutes", output)
        _, output, _ = self.run_tir("nowruz", "1402", "-C")
        self.assertIn("20 March 2023, 21:25 UTC", output)
        self.assertIn("days ago", output)

    def test_config(self):
        status, output, _ = self.run_tir("config", "-C")
        self.assertEqual(status, 0)
        self.assertIn("reminders      7", output)
        _, output, _ = self.run_tir("config", "style", "compact")
        self.assertIn("style = compact", output)
        _, output, _ = self.run_tir("-C", "-q", "-H")
        self.assertIn(" Sh Ye Do Se Ch Pa Jo", output)
        _, output, _ = self.run_tir("config", "style")
        self.assertEqual(output.strip(), "compact")
        _, output, _ = self.run_tir("config", "style", "--unset")
        self.assertIn("back to its default: modern", output)
        self.run_tir("config", "notifications", "off")
        notify.notify.reset_mock()
        self.run_tir("-C")
        notify.notify.assert_not_called()
        self.run_tir("config", "city", "mashhad")
        _, output, _ = self.run_tir("azan", "-C")
        self.assertIn("Mashhad", output)
        for arguments, message in ((("config", "colour"), "unknown setting"), (("config", "style", "x"), "one of")):
            status, _, errors = self.run_tir(*arguments)
            self.assertEqual((status, message in errors), (2, True))
        _, output, _ = self.run_tir("config", "--path")
        self.assertTrue(output.strip().endswith("config.ini"))

    def test_doctor(self):
        with mock.patch.object(shells, "startup_file", return_value=None):
            status, output, _ = self.run_tir("doctor", "-o", "-C")
        self.assertEqual(status, 0)
        self.assertIn("tir ", output)
        self.assertIn("Tehran (default)", output)
        self.assertIn("Windows PowerShell", output)
        self.assertIn("not installed", output)

    def test_fal(self):
        ghazal = fal.Ghazal(
            "Ghazal 1", [("first", "second"), ("third", "fourth")], "https://ganjoor.net/hafez/ghazal/sh1"
        )
        with mock.patch.object(fal, "fetch", return_value=ghazal):
            status, output, _ = self.run_tir("fal", "-C")
        self.assertEqual(status, 0)
        self.assertIn("Ghazal 1", output)
        self.assertEqual(
            [word for word in ("first", "second", "third", "fourth") if word in output],
            ["first", "second", "third", "fourth"],
        )
        self.assertIn("https://ganjoor.net/hafez/ghazal/sh1", output)
        self.assertTrue(any("first" in line and "second" in line for line in output.splitlines()))
        with mock.patch.object(fal, "fetch", return_value=ghazal), mock.patch.dict(os.environ, {"COLUMNS": "20"}):
            _, output, _ = self.run_tir("fal", "-C")  # narrow: a hemistich a line
        self.assertFalse(any("first" in line and "second" in line for line in output.splitlines()))
        status, _, errors = self.run_tir("hafez", "-o")
        self.assertEqual((status, "needs the internet" in errors), (2, True))
        with mock.patch.object(fal, "fetch", side_effect=fal.FalError("ganjoor.net is not reachable")):
            status, _, errors = self.run_tir("fal")
        self.assertEqual((status, "ganjoor.net is not reachable" in errors), (2, True))

    def test_browse_without_a_terminal(self):
        status, output, _ = self.run_tir("browse", "1405/11/22", "-C")
        self.assertEqual(status, 0)
        self.assertIn(">22<", output)
        self.assertIn("Bahman 1405", output)
        self.assertIn("11 February 2027", output)
        _, output, _ = self.run_tir("cal", "-i", "-C")
        self.assertIn(">10<", output)
        self.assertIn("Dey 1405", output)
        status, _, errors = self.run_tir("browse", "someday")
        self.assertEqual((status, "is not a date" in errors), (2, True))

    def test_themes(self):
        status, output, _ = self.run_tir("themes", "-C", "--ascii")
        self.assertEqual(status, 0)
        for name in style.THEMES:
            self.assertIn(f" {name} ", output)
        self.assertIn("+ default", output)
        self.run_tir("config", "theme", "nord")
        _, output, _ = self.run_tir("themes", "-C", "--ascii")
        self.assertIn("+ nord", output)
        self.assertNotIn("+ default", output)
        status, _, errors = self.run_tir("config", "theme", "neon")
        self.assertEqual((status, "one of" in errors), (2, True))

    def test_completion(self):
        status, output, _ = self.run_tir("completion", "bash")
        self.assertEqual(status, 0)
        self.assertIn("complete -F", output)
        self.assertIn("browse", output)
        _, output, _ = self.run_tir("completion", "powershell")
        self.assertIn("Register-ArgumentCompleter", output)
        _, output, _ = self.run_tir("completion", "fish")
        self.assertIn("complete -c tir", output)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.run_tir("completion", "tcsh")

    def test_update(self):
        with mock.patch.object(update, "latest", return_value=__version__):
            status, output, _ = self.run_tir("update")
        self.assertEqual((status, output.strip()), (0, f"tir {__version__} is the latest version."))
        with (
            mock.patch.object(update, "latest", return_value="99.01.01"),
            mock.patch.object(update, "install") as install,
        ):
            _, output, _ = self.run_tir("update", "--check")
            install.assert_not_called()
        self.assertIn("tir 99.01.01 is out", output)
        self.assertIn("Install it with: tir update", output)
        _, output, _ = self.run_tir("greet", "-C")  # remembered by update --check
        self.assertIn("tir 99.01.01 is out: tir update", output)
        self.run_tir("config", "update_check", "off")
        _, output, _ = self.run_tir("greet", "-C")
        self.assertNotIn("is out", output)
        with (
            mock.patch.object(update, "latest", return_value="99.01.01"),
            mock.patch.object(update, "install", return_value="tir 99.01.01 is installed.") as install,
        ):
            status, output, _ = self.run_tir("upgrade")
        install.assert_called_once_with("99.01.01")
        self.assertEqual(output.splitlines()[-1], "tir 99.01.01 is installed.")
        with mock.patch.object(update, "latest", side_effect=update.UpdateError("GitHub is not reachable")):
            status, _, errors = self.run_tir("update")
        self.assertEqual((status, "GitHub is not reachable" in errors), (2, True))

    def test_agenda(self):
        self.run_tir("events", "add", "1405/10/12", "Lunch")
        status, output, _ = self.run_tir("agenda", "-C")
        self.assertEqual(status, 0)
        lines = output.splitlines()
        self.assertEqual(lines[0], "  Agenda · 10 Dey \u2013 10 Bahman 1405")
        self.assertRegex(output, r"in 2 days\s+Shanbeh\s+12 Dey\s+Lunch")
        self.assertRegex(output, r"in 6 days\s+4-Shanbeh\s+16 Dey\s+Mab'ath \*")
        _, output, _ = self.run_tir("agenda", "10", "--fa", "-C")
        self.assertIn("برنامهٔ روزهای پیش رو", output)
        self.assertIn("مبعث رسول اکرم (ص)", output)
        status, _, errors = self.run_tir("agenda", "400")
        self.assertEqual((status, "between 1 and 366" in errors), (2, True))

    def test_prompt(self):
        status, output, _ = self.run_tir("prompt")
        self.assertEqual((status, output.strip()), (0, "10 Dey"))
        with mock.patch.dict(os.environ, {"TIR_PERSIAN": "logical"}):
            _, output, _ = self.run_tir("prompt", "{weekday_fa} {jd} {jmonth_fa}", "-p")
        self.assertEqual(output.strip(), "پنج\u200cشنبه ۱۰ دی")
        _, output, _ = self.run_tir("prompt", "--print", "starship")
        self.assertIn("[custom.tir]", output)
        status, _, errors = self.run_tir("prompt", "{nonsense}")
        self.assertEqual((status, "unknown field {nonsense}" in errors), (2, True))

    def test_notify(self):
        from tir import notifier

        with (
            mock.patch.object(notifier, "installed", return_value=""),
            mock.patch.object(notifier, "running", return_value=None),
        ):
            status, output, _ = self.run_tir("notify", "-C", "--ascii")
        self.assertEqual(status, 0)
        self.assertIn("no (tir notify install)", output)
        self.assertRegex(output, r"Azan-e Maghreb: 17:2\d in Tehran")  # at 16:08
        notify.notify.reset_mock()
        _, output, _ = self.run_tir("notify", "test")
        notify.notify.assert_called_once_with("tir", "Notifications work.")
        self.assertIn("A notification was sent", output)
        with mock.patch.object(notifier, "install", return_value="HKCU\\Run (tir notifications)") as install:
            _, output, _ = self.run_tir("notify", "install", "-C")
        install.assert_called_once_with()
        self.assertIn("from every login on (HKCU\\Run (tir notifications))", output)
        with mock.patch.object(notifier, "uninstall", return_value=True):
            _, output, _ = self.run_tir("notify", "remove")
        self.assertEqual(output.strip(), "tir no longer notifies you.")
        with (
            mock.patch.object(notifier, "installed", return_value=""),
            mock.patch.object(notifier, "running", return_value=None),
        ):
            _, output, _ = self.run_tir("notify", "--json")
        self.assertEqual(json.loads(output)["next"][0]["title"], "Azan-e Maghreb")

    def test_events_import(self):
        path = pathlib.Path(self.directory.name) / "calendar.ics"
        path.write_text(
            "BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Flight\nDTSTART:20270214T130000Z\nEND:VEVENT\n"
            "BEGIN:VEVENT\nSUMMARY:Sara\nDTSTART;VALUE=DATE:19910803\nRRULE:FREQ=YEARLY\nEND:VEVENT\n"
            "BEGIN:VEVENT\nSUMMARY:Gym\nDTSTART;VALUE=DATE:20270104\nRRULE:FREQ=WEEKLY\nEND:VEVENT\n"
            "END:VCALENDAR\n",
            encoding="utf-8",
        )
        _, output, _ = self.run_tir("events", "import", str(path), "--dry-run")
        self.assertTrue(output.startswith("Would add 2 of the 3 events; left out: 1 repeating"))
        status, output, _ = self.run_tir("events", "import", str(path))
        self.assertEqual(status, 0)
        self.assertIn("  1405/11/25 Flight 16:30", output)
        self.assertIn("  yearly g:08-03 Sara", output)
        _, output, _ = self.run_tir("events", "import", str(path))
        self.assertIn("Nothing to add from the 3 events; left out: 1 repeating monthly, weekly or daily", output)
        self.assertIn("2 already there", output)
        status, _, errors = self.run_tir("events", "import", str(path) + ".missing")
        self.assertEqual((status, "could not read" in errors), (2, True))
        status, _, errors = self.run_tir("events", "import", str(pathlib.Path(__file__)))
        self.assertEqual((status, "has no events" in errors), (2, True))

    def test_persian(self):
        self.run_tir("config", "language", "fa")
        _, output, _ = self.run_tir("greet", "-C")
        self.assertTrue(output.startswith("| پنج\u200cشنبه ۱۰ دی ۱۴۰۵"), output)
        _, output, _ = self.run_tir("azan", "-C")
        self.assertIn("اوقات شرعی", output)
        self.assertIn("اذان مغرب    ۱۷:۲۰", output)
        _, output, _ = self.run_tir("holidays", "-C")
        self.assertIn("مبعث", output)
        status, _, errors = self.run_tir("config", "language", "de")
        self.assertEqual((status, "one of: en, fa" in errors), (2, True))

    def test_stale_calendar_when_time_ir_is_down(self):
        self.run_tir("year", "-C")  # saves the calendar of 1405
        later = NOW + datetime.timedelta(days=3)
        output, errors = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(timeir, "fetch_snapshot", side_effect=timeir.TimeIrUnavailable("down")),
            mock.patch.object(timeir, "fetch_year", side_effect=timeir.TimeIrUnavailable("down")),
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(errors),
        ):
            cli.main(["-C", "-q", "-H"], now=later)
        self.assertIn("Qamari: 1-Shanbeh  24   Rajab(07) 1448", output.getvalue())
        self.assertIn("[13]", output.getvalue())
        self.assertIn("saved on 31 Dec 2026", errors.getvalue())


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
