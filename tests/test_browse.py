import datetime
import io
import os
import tempfile
import unittest
from unittest import mock

import helpers
from tir import browse, events, jalali, prayer
from tir.data import Data
from tir.style import ASCII_GLYPHS, UNICODE_GLYPHS, Painter


class BrowseTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        environment = mock.patch.dict(os.environ, {"TIR_CACHE_DIR": self.directory.name})
        environment.start()
        self.addCleanup(environment.stop)
        self.data = Data(helpers.TODAY, offline=True)
        self.city = prayer.find_city("gonabad")

    def test_keys(self):
        today = helpers.TODAY  # 10 Dey 1405
        self.assertEqual(browse.move(today, "right", today), today + datetime.timedelta(days=1))
        self.assertEqual(browse.move(today, "up", today), today - datetime.timedelta(days=7))
        self.assertEqual(browse.move(today, "pagedown", today), jalali.to_gregorian(1405, 11, 10))
        self.assertEqual(
            browse.move(jalali.to_gregorian(1405, 6, 31), "pagedown", today), jalali.to_gregorian(1405, 7, 30)
        )
        self.assertEqual(
            browse.move(jalali.to_gregorian(1405, 1, 5), "pageup", today), jalali.to_gregorian(1404, 12, 5)
        )
        self.assertEqual(browse.move(jalali.to_gregorian(1405, 3, 3), "home", today), today)
        self.assertEqual(browse.move(today, "", today), today)
        self.assertEqual(
            browse.move(jalali.to_gregorian(1633, 12, 20), "pagedown", today), jalali.to_gregorian(1633, 12, 20)
        )

    def test_escape_sequences(self):
        self.assertEqual(browse.decode("[D"), "left")
        self.assertEqual(browse.decode("[6~"), "pagedown")
        self.assertEqual(browse.decode(""), "quit")
        self.assertEqual(browse.decode("[Z"), "")

    def test_frame(self):
        reminders = [events.parse_line("yearly 10/16 Party")]
        chosen = jalali.to_gregorian(1405, 10, 16)
        lines = browse.frame(self.data, chosen, self.city, Painter(None, UNICODE_GLYPHS), reminders)
        text = "\n".join(lines)
        self.assertIn(">16<", text)  # the chosen day, without colors
        self.assertIn("4-Shanbeh 16 Dey 1405", text)
        self.assertIn("Yours", text)
        self.assertIn("Party", text)
        self.assertIn("Azan-e Sobh", text)
        self.assertIn("(Gonabad)", text)
        self.assertIn("Moon", text)
        self.assertIn("in 6 days", text)
        ascii_lines = browse.frame(self.data, chosen, self.city, Painter(None, ASCII_GLYPHS))
        self.assertTrue(all(line.isascii() for line in ascii_lines))

    def test_without_a_terminal(self):
        stream = io.StringIO()
        self.assertEqual(browse.run(self.data, self.city, Painter(None), stream=stream), 0)
        self.assertIn("5-Shanbeh 10 Dey 1405", stream.getvalue())


if __name__ == "__main__":
    unittest.main()
