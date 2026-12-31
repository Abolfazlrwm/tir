import contextlib
import datetime
import io
import os
import tempfile
import unittest
from unittest import mock

from tir import cache, cli, jalali, timeir
from tir.model import Quote

TODAY = datetime.date(2026, 12, 31)


class TemporaryCacheMixin:
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.environment = mock.patch.dict(os.environ, {"TIR_CACHE_DIR": self.directory.name})
        self.environment.start()

    def tearDown(self):
        self.environment.stop()
        self.directory.cleanup()


class CacheTest(TemporaryCacheMixin, unittest.TestCase):
    def test_round_trip(self):
        snapshot = jalali.offline_snapshot(TODAY)
        snapshot = type(snapshot)(**dict(snapshot.__dict__, quote=Quote("متن", "نویسنده")))
        cache.save(snapshot, TODAY)
        self.assertEqual(cache.load(TODAY), snapshot)
        self.assertIsNone(cache.load(TODAY + datetime.timedelta(days=1)))

    def test_broken_file(self):
        cache.cache_file().parent.mkdir(parents=True, exist_ok=True)
        cache.cache_file().write_text("{not json", encoding="utf-8")
        self.assertIsNone(cache.load(TODAY))


class LoadSnapshotTest(TemporaryCacheMixin, unittest.TestCase):
    def test_downloads_once_a_day(self):
        online = jalali.offline_snapshot(TODAY)
        online = type(online)(**dict(online.__dict__, source="time.ir"))
        with mock.patch.object(timeir, "fetch_snapshot", return_value=online) as fetch:
            self.assertEqual(cli.load_snapshot(TODAY), (online, None))
            self.assertEqual(cli.load_snapshot(TODAY), (online, None))
            self.assertEqual(fetch.call_count, 1)
            cli.load_snapshot(TODAY, refresh=True)
            self.assertEqual(fetch.call_count, 2)

    def test_falls_back_to_offline(self):
        for error in (timeir.TimeIrUnavailable("no network"), timeir.TimeIrFormatError("new design")):
            with mock.patch.object(timeir, "fetch_snapshot", side_effect=error):
                snapshot, warning = cli.load_snapshot(TODAY)
            self.assertEqual(snapshot.source, "offline")
            self.assertIn(str(error), warning)
            self.assertIsNone(cache.load(TODAY))

    def test_offline_never_downloads(self):
        with mock.patch.object(timeir, "fetch_snapshot") as fetch:
            snapshot, warning = cli.load_snapshot(TODAY, offline=True)
        fetch.assert_not_called()
        self.assertEqual(snapshot.source, "offline")
        self.assertIsNone(warning)


class MainTest(TemporaryCacheMixin, unittest.TestCase):
    def run_main(self, *arguments):
        output = io.StringIO()
        errors = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            status = cli.main(list(arguments))
        return status, output.getvalue(), errors.getvalue()

    def test_offline_run(self):
        status, output, errors = self.run_main("-o", "-q", "-H", "-C")
        self.assertEqual(status, 0, errors)
        self.assertIn("Emruz:", output)
        self.assertIn("Shanbe", output)
        self.assertNotIn("\033[", output)

    def test_about(self):
        status, output, _ = self.run_main("-a")
        self.assertEqual(status, 0)
        self.assertIn("Pouriya Jahanbakhsh", output)

    def test_notification_failure_is_a_warning(self):
        with mock.patch.object(cli.notify, "notify", side_effect=cli.notify.NotificationError("no notifier")):
            with mock.patch.object(cli.notify, "holiday_notification", return_value=("time.ir", "text")):
                status, output, errors = self.run_main("-o", "-C")
        self.assertEqual(status, 0)
        self.assertIn("Notification skipped: no notifier", errors)

    def test_no_color_environment(self):
        with mock.patch.dict(os.environ, {"NO_COLOR": "1", "FORCE_COLOR": "1"}):
            self.assertFalse(cli.use_colors(True))
        with mock.patch.dict(os.environ, {"FORCE_COLOR": "1"}):
            os.environ.pop("NO_COLOR", None)
            self.assertTrue(cli.use_colors(True, io.StringIO()))
            self.assertFalse(cli.use_colors(False))
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NO_COLOR", None)
            os.environ.pop("FORCE_COLOR", None)
            self.assertFalse(cli.use_colors(True, io.StringIO()))  # not a terminal


if __name__ == "__main__":
    unittest.main()
