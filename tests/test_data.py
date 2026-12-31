import datetime
import os
import tempfile
import unittest
from unittest import mock

import helpers
from tir import cache, jalali, timeir
from tir.data import Data


class TemporaryCache(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.environment = mock.patch.dict(os.environ, {"TIR_CACHE_DIR": self.directory.name})
        self.environment.start()

    def tearDown(self):
        self.environment.stop()
        self.directory.cleanup()


class CacheTest(TemporaryCache):
    def test_round_trip(self):
        cache.save("example", {"value": "مقدار"}, helpers.TODAY)
        self.assertEqual(cache.load("example", helpers.TODAY), {"value": "مقدار"})
        self.assertIsNone(cache.load("example", helpers.TODAY + datetime.timedelta(days=1)))
        cache.clear()
        self.assertIsNone(cache.load("example", helpers.TODAY))

    def test_broken_file(self):
        cache.cache_dir().mkdir(parents=True, exist_ok=True)
        cache.cache_file("example").write_text("{not json", encoding="utf-8")
        self.assertIsNone(cache.load("example", helpers.TODAY))


class DataTest(TemporaryCache):
    def fetchers(self, home=None, year=None, prayer=None):
        return (
            mock.patch.object(
                timeir, "fetch_snapshot", side_effect=home or (lambda: timeir.parse_homepage(helpers.home_page()))
            ),
            mock.patch.object(
                timeir, "fetch_year", side_effect=year or (lambda: timeir.parse_year_page(helpers.year_page()))
            ),
            mock.patch.object(
                timeir,
                "fetch_prayer_times",
                side_effect=prayer or (lambda: timeir.parse_prayer_page(helpers.prayer_page())),
            ),
        )

    def test_downloads_once_a_day(self):
        home, year, _ = self.fetchers()
        with home as fetch_home, year as fetch_year:
            data = Data(helpers.TODAY)
            data.prefetch()
            self.assertEqual(data.snapshot().source, "time.ir")
            self.assertEqual(data.year().source, "time.ir")
            again = Data(helpers.TODAY)
            self.assertEqual(again.snapshot(), data.snapshot())
            self.assertEqual(again.year(), data.year())
            self.assertEqual((fetch_home.call_count, fetch_year.call_count), (1, 1))
            Data(helpers.TODAY, refresh=True).snapshot()
            self.assertEqual(fetch_home.call_count, 2)

    def test_other_years_are_offline(self):
        _, year, _ = self.fetchers()
        with year as fetch_year:
            calendar = Data(helpers.TODAY).year(1406)
        self.assertEqual(calendar.source, "offline")
        fetch_year.assert_not_called()

    def test_falls_back_when_time_ir_is_not_reachable(self):
        unreachable = timeir.TimeIrUnavailable("no network")
        home, year, _ = self.fetchers(home=unreachable, year=unreachable)
        with home as fetch_home, year as fetch_year:
            data = Data(helpers.TODAY)
            self.assertEqual(data.snapshot().source, "offline")
            self.assertEqual(data.year().source, "offline")
            self.assertEqual(fetch_year.call_count, 0)  # no second wait for an unreachable site
        self.assertEqual(len(data.warnings), 1)
        self.assertIn("not reachable", data.warnings[0])
        self.assertIsNone(cache.load("today", helpers.TODAY))
        self.assertEqual(fetch_home.call_count, 1)

    def test_falls_back_when_the_page_has_changed(self):
        home, _, _ = self.fetchers(home=timeir.TimeIrFormatError("new design"))
        with home:
            data = Data(helpers.TODAY)
            self.assertEqual(data.snapshot().source, "offline")
        self.assertIn("please report it", data.warnings[0])

    def test_offline_never_downloads(self):
        home, year, prayer = self.fetchers()
        with home as fetch_home, year as fetch_year, prayer as fetch_prayer:
            data = Data(helpers.TODAY, offline=True)
            data.prefetch()
            self.assertIsNone(data.official_prayer_times())
        for fetch in (fetch_home, fetch_year, fetch_prayer):
            fetch.assert_not_called()
        self.assertEqual(data.warnings, [])

    def test_official_prayer_times_of_today_only(self):
        _, _, prayer = self.fetchers()
        with prayer:
            times = Data(helpers.TODAY).official_prayer_times()
            tomorrow = Data(helpers.TODAY + datetime.timedelta(days=1)).official_prayer_times()
        self.assertEqual((times.place, times.source, times.times["fajr"]), ("Tehran", "time.ir", "05:43"))
        self.assertIsNone(tomorrow)  # the page still shows the times of 10 Dey

    def test_current_year(self):
        self.assertEqual(Data(helpers.TODAY).current_year, 1405)
        self.assertEqual(jalali.from_gregorian(helpers.TODAY)[0], 1405)


if __name__ == "__main__":
    unittest.main()
