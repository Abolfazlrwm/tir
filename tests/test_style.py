import datetime
import io
import os
import unittest
from unittest import mock

from tir import astro, config, style


class ThemesTest(unittest.TestCase):
    def test_every_theme_has_every_style(self):
        for name, palette in style.THEMES.items():
            with self.subTest(theme=name):
                self.assertEqual(set(palette), set(style.THEME))
        self.assertEqual(tuple(style.THEMES), config.setting("theme").choices)

    def test_painter(self):
        with mock.patch.dict(os.environ, {"FORCE_COLOR": "1"}):
            os.environ.pop("NO_COLOR", None)
            paint = style.painter(stream=io.StringIO(), theme="nord")
            self.assertIn("38;5;", paint("x", "weekday"))
            self.assertEqual(style.painter(stream=io.StringIO(), theme="missing").theme, style.THEME)
            self.assertEqual(paint.persian, "logical")  # not a terminal

    def test_persian(self):
        text = "\u0645\u0628\u0639\u062b"
        self.assertEqual(style.Painter(None).fa(text), text)
        self.assertNotEqual(style.Painter(None, persian="visual").fa(text), text)


class MoonTest(unittest.TestCase):
    def test_phases(self):
        full = astro.moon(datetime.datetime(2025, 3, 14, 10, 25))  # a full moon (and an eclipse)
        self.assertEqual(full[0], "Full moon")
        self.assertGreater(full[1], 0.97)
        new = astro.moon(datetime.datetime(2025, 3, 29, 14, 28))  # a new moon (and an eclipse)
        self.assertEqual(new[0], "New moon")
        self.assertLess(new[1], 0.03)
        quarter = astro.moon(datetime.datetime(2025, 3, 6, 20, 0))  # first quarter on 6 March
        self.assertEqual(quarter[0], "First quarter")


if __name__ == "__main__":
    unittest.main()
