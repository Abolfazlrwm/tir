import datetime
import os
import plistlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import helpers
from tir import config, events, jalali, notifier, prayer, timeir

TODAY = helpers.TODAY  # 10 Dey 1405
YEAR = timeir.parse_year_page(helpers.year_page())
CITY = prayer.find_city("gonabad")


def day(month, number):
    return jalali.to_gregorian(1405, month, number)


class NotifierCase(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        folders = {
            "TIR_CACHE_DIR": os.path.join(self.directory.name, "cache"),
            "TIR_CONFIG_DIR": os.path.join(self.directory.name, "config"),
            "XDG_CONFIG_HOME": os.path.join(self.directory.name, "xdg"),
        }
        environment = mock.patch.dict(os.environ, folders)
        environment.start()
        self.addCleanup(environment.stop)
        for name in ("TIR_CITY", "TIR_COMMAND"):
            os.environ.pop(name, None)
        config.forget()
        self.addCleanup(config.forget)


class AlertsTest(NotifierCase):
    def test_azans(self):
        times = prayer.compute(CITY, TODAY)
        found = notifier.alerts(TODAY, CITY, YEAR, times)
        self.assertEqual([alert.key for alert in found], ["azan-fajr", "azan-dhuhr", "azan-maghrib"])
        dhuhr = found[1]
        self.assertEqual((dhuhr.title, dhuhr.message), ("Azan-e Zohr", f"{times.times['dhuhr']} in Gonabad"))
        self.assertEqual(f"{dhuhr.moment:%H:%M}", times.times["dhuhr"])
        early = notifier.alerts(TODAY, CITY, YEAR, times, before=10)
        self.assertEqual(early[1].moment, dhuhr.moment - datetime.timedelta(minutes=10))
        self.assertEqual(early[1].title, "Azan-e Zohr in 10 minutes")
        persian = notifier.alerts(TODAY, CITY, YEAR, times, persian=True)
        self.assertEqual(persian[1].title, "اذان ظهر")
        self.assertTrue(persian[1].message.endswith("به افق گناباد"))
        self.assertEqual(notifier.alerts(TODAY, CITY, YEAR, times, azan=False), [])

    def test_ramadan(self):
        first = day(11, 19)  # 1 Ramezan 1448
        found = {alert.key: alert.title for alert in notifier.alerts(first, CITY, YEAR, prayer.compute(CITY, first))}
        self.assertEqual((found["azan-fajr"], found["azan-maghrib"]), ("End of Sahar", "Iftar"))

    def test_events_and_holidays(self):
        eve = day(10, 15)  # the day before Mab'ath
        reminders = [events.parse_line("1405/10/15 Dentist"), events.parse_line("1405/10/20 Later")]
        found = notifier.alerts(eve, CITY, YEAR, prayer.compute(CITY, eve), reminders, azan=False)
        self.assertEqual(
            [(alert.moment.hour, alert.key, alert.title, alert.message) for alert in found],
            [
                (9, "events", "Today", "Dentist"),
                (20, "holiday", "Tomorrow is a holiday", "Mab'ath"),
            ],
        )
        persian = notifier.alerts(eve, CITY, YEAR, prayer.compute(CITY, eve), azan=False, persian=True)
        self.assertEqual((persian[0].title, persian[0].message), ("فردا تعطیل است", "مبعث رسول اکرم (ص)"))
        last = day(12, 29)  # the Tahvil, and Nowruz tomorrow (from the offline calendar of 1406)
        found = notifier.alerts(last, CITY, YEAR, prayer.compute(CITY, last), azan=False)
        self.assertEqual(
            [(f"{alert.moment:%H:%M}", alert.key, alert.message) for alert in found],
            [
                ("20:00", "holiday", "Nowruz"),
                ("23:55", "tahvil", "Tahvil-e Sal 1406"),
            ],
        )

    def test_due(self):
        alert = notifier.Alert(datetime.datetime(2026, 12, 31, 11, 39), "azan-dhuhr", "Azan-e Zohr", "11:39")
        moment = alert.moment
        self.assertEqual(notifier.due([alert], moment, set()), [alert])
        self.assertEqual(notifier.due([alert], moment + datetime.timedelta(minutes=19), set()), [alert])
        self.assertEqual(notifier.due([alert], moment + notifier.GRACE, set()), [])  # after a sleep: too late
        self.assertEqual(notifier.due([alert], moment - datetime.timedelta(seconds=1), set()), [])
        self.assertEqual(notifier.due([alert], moment, {"azan-dhuhr"}), [])


class WatchTest(NotifierCase):
    def test_watch(self):
        config.save("city", "gonabad")
        times = prayer.compute(CITY, TODAY)
        hour, minute = (int(part) for part in times.times["dhuhr"].split(":"))
        dhuhr = datetime.datetime.combine(TODAY, datetime.time(hour, minute))
        moments = iter([dhuhr - datetime.timedelta(minutes=5), dhuhr + datetime.timedelta(seconds=30), dhuhr])
        sleeps, sent = [], []
        self.assertTrue(
            notifier.watch(
                clock=lambda: next(moments),
                sleep=sleeps.append,
                send=lambda title, message, timeout: sent.append((title, message)),
                rounds=3,
            )
        )
        self.assertEqual(sent, [("Azan-e Zohr", f"{times.times['dhuhr']} in Gonabad")])  # once
        self.assertEqual(sleeps[0], 60.0)  # at least every minute
        self.assertEqual(notifier.sent_today(TODAY), {"azan-dhuhr"})
        self.assertIsNone(notifier.running())  # the lock is given back

    def test_one_watcher_at_a_time(self):
        folder = Path(os.environ["TIR_CACHE_DIR"])
        folder.mkdir(parents=True, exist_ok=True)
        (folder / notifier.PID_FILE).write_text(str(os.getppid()), encoding="ascii")  # a process that runs
        self.assertEqual(notifier.running(), os.getppid())
        self.assertFalse(notifier.watch(rounds=1, sleep=lambda seconds: None, send=lambda *arguments: None))
        (folder / notifier.PID_FILE).write_text("999999999", encoding="ascii")  # gone
        self.assertIsNone(notifier.running())

    def test_status_json(self):
        config.save("city", "gonabad")
        import json

        status = json.loads(notifier.status_json(datetime.datetime.combine(TODAY, datetime.time(0, 30))))
        self.assertEqual((status["installed"], status["running"]), ("", None))
        self.assertEqual([item["title"] for item in status["next"]], ["Azan-e Sobh", "Azan-e Zohr", "Azan-e Maghreb"])


class LoginTest(NotifierCase):
    def test_launcher(self):
        with mock.patch.dict(os.environ, {"TIR_COMMAND": "/home/me/.local/bin/tir"}):
            self.assertEqual(notifier.launcher(), ["/home/me/.local/bin/tir", "notify", "watch"])
        folder = Path(self.directory.name)
        for name in ("tir.exe", "tirw.exe"):
            (folder / name).write_bytes(b"")
        with (
            mock.patch.object(sys, "frozen", True, create=True),
            mock.patch.object(sys, "executable", str(folder / "tir.exe")),
        ):
            self.assertEqual(notifier.launcher(), [str(folder / "tirw.exe"), "notify", "watch"])
        command = notifier.launcher()
        self.assertEqual(command[-2:], ["notify", "watch"])
        if os.name == "nt" and Path(sys.executable).with_name("pythonw.exe").exists():
            self.assertTrue(command[0].lower().endswith("pythonw.exe"))  # no window

    def test_linux(self):
        command = ["/opt/my tir/python", "-c", "import sys; main()", "notify", "watch"]
        self.assertIn(
            'Exec="/opt/my tir/python" -c "import sys; main()" notify watch\n', notifier.desktop_entry(command)
        )
        with mock.patch.object(sys, "platform", "linux"):
            where = notifier.install(command, start_now=False)
            self.assertEqual(Path(where), Path(os.environ["XDG_CONFIG_HOME"]) / "autostart" / "tir-notify.desktop")
            self.assertEqual(notifier.installed(), where)
            self.assertTrue(notifier.uninstall())
            self.assertEqual(notifier.installed(), "")
            self.assertFalse(notifier.uninstall())

    def test_macos(self):
        command = ["/usr/local/bin/tir", "notify", "watch"]
        home = Path(self.directory.name) / "home"
        with mock.patch.object(sys, "platform", "darwin"), mock.patch.object(Path, "home", return_value=home):
            where = notifier.install(command, start_now=False)
            agent = plistlib.loads(Path(where).read_bytes())
            self.assertEqual(
                (agent["Label"], agent["ProgramArguments"], agent["RunAtLoad"]), (notifier.LABEL, command, True)
            )
            self.assertEqual(agent["EnvironmentVariables"]["TIR_CACHE_DIR"], os.environ["TIR_CACHE_DIR"])
            with mock.patch.object(notifier, "_run", return_value=True) as run:
                self.assertTrue(notifier.uninstall())
            run.assert_called_once()
            self.assertFalse(Path(where).exists())


if __name__ == "__main__":
    unittest.main()
