import datetime
import io
import os
import re
import tempfile
import unittest
from unittest import mock

import helpers
from tir import live, prayer
from tir.data import Data
from tir.style import ASCII_GLYPHS, THEME, UNICODE_GLYPHS, Painter

ANSI = re.compile(r"\033\[[0-9;]*m")
NOW = datetime.datetime(2026, 12, 31, 7, 13, 5)


class BigTextTest(unittest.TestCase):
    def test_shape(self):
        rows = live.big_text("07:13:05")
        self.assertEqual(len(rows), 3)
        self.assertEqual({len(row) for row in rows}, {len(rows[0])})
        self.assertEqual(len(rows[0]), 6 * 6 + 2 * 2 + 7 * 2)  # six digits, two colons, seven gaps
        self.assertTrue(rows[0].startswith("██▀▀██"))

    def test_ascii(self):
        rows = live.big_text("10:00", unicode=False)
        self.assertTrue(all(row.isascii() for row in rows))
        self.assertIn("#", rows[0])


class FrameTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        environment = mock.patch.dict(os.environ, {"TIR_CACHE_DIR": self.directory.name})
        environment.start()
        self.addCleanup(environment.stop)
        self.data = Data(helpers.TODAY, offline=True)
        self.city = prayer.find_city("gonabad")

    def test_plain(self):
        lines = live.frame(self.data, self.city, NOW, Painter(None, UNICODE_GLYPHS))
        text = "\n".join(lines)
        box = lines[:9]
        self.assertTrue(box[0].startswith("╭") and box[-1].startswith("╰"))
        self.assertEqual({len(line) for line in box}, {live.WIDTH})
        self.assertIn("5-Shanbeh 10 Dey 1405", text)
        self.assertIn("Thursday 31 December 2026", text)
        self.assertIn("Next azan     Azan-e Zohr 11:38", text)
        self.assertIn("in 4h 24m 55s · Gonabad", text)
        self.assertIn("Next holiday  ", text)
        self.assertIn("Nowruz 1406   in 80 days", text)
        self.assertTrue(lines[-1].startswith("Ctrl+C to quit"))

    def test_colors_keep_the_layout(self):
        plain = live.frame(self.data, self.city, NOW, Painter(None, UNICODE_GLYPHS))
        colored = [ANSI.sub("", line) for line in live.frame(self.data, self.city, NOW, Painter(THEME, UNICODE_GLYPHS))]
        self.assertEqual(colored[:9], plain[:9])

    def test_ascii(self):
        lines = live.frame(self.data, self.city, NOW, Painter(None, ASCII_GLYPHS))
        self.assertTrue(all(line.isascii() for line in lines))

    def test_run_prints_once_without_a_terminal(self):
        stream = io.StringIO()
        self.assertEqual(live.run(self.data, self.city, Painter(None), lambda day: self.data, stream), 0)
        self.assertIn("Next azan", stream.getvalue())


if __name__ == "__main__":
    unittest.main()
