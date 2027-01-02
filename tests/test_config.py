import os
import tempfile
import unittest
from unittest import mock

from tir import config, prayer


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        environment = mock.patch.dict(os.environ, {"TIR_CONFIG_DIR": self.directory.name})
        environment.start()
        self.addCleanup(environment.stop)
        os.environ.pop("TIR_CITY", None)
        config.forget()
        self.addCleanup(config.forget)

    def test_defaults(self):
        self.assertEqual(config.get("city"), "tehran")
        self.assertEqual(config.get("reminders"), "7")
        self.assertFalse(config.is_on("greeting_once"))
        self.assertEqual(config.config_file().parent, config.config_dir())

    def test_save_and_read(self):
        path = config.save("greeting_once", "yes")
        self.assertTrue(config.is_on("greeting_once"))
        config.save("city", "shira")
        self.assertEqual(config.get("city"), "shiraz")
        config.save("style", "Classic")
        self.assertEqual(config.get("style"), "classic")
        config.save("reminders", "۱۴")
        self.assertEqual(config.get("reminders"), "14")
        content = path.read_text(encoding="utf-8")
        self.assertTrue(content.startswith("# Settings of tir"))
        self.assertIn("city = shiraz\n", content)
        config.save("city", None)
        self.assertEqual(config.get("city"), "tehran")
        self.assertNotIn("city", path.read_text(encoding="utf-8"))

    def test_keeps_the_other_lines(self):
        path = config.config_file()
        path.write_text("[tir]\n# my settings\nstyle=compact\nunknown = 1\n", encoding="utf-8")
        self.assertEqual(config.get("style"), "compact")
        config.save("style", "modern")
        self.assertEqual(path.read_text(encoding="utf-8"), "[tir]\n# my settings\nstyle = modern\nunknown = 1\n")

    def test_wrong_values(self):
        for key, value, message in (
            ("style", "fancy", "must be one of"),
            ("greeting_once", "maybe", "on or off"),
            ("reminders", "100", "between 0 and 60"),
            ("reminders", "soon", "number of days"),
            ("city", "atlantis", "unknown city"),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError) as caught:
                config.save(key, value)
            self.assertIn(message, str(caught.exception))
        with self.assertRaises(KeyError):
            config.setting("colour")

    def test_a_wrong_value_in_the_file_is_ignored(self):
        config.config_file().write_text("style = fancy\nreminders = x\n", encoding="utf-8")
        self.assertEqual(config.get("style"), "modern")
        self.assertEqual(config.get("reminders"), "7")

    def test_city_of_the_prayer_times(self):
        config.save("city", "mashhad")
        self.assertEqual(prayer.default_city().key, "mashhad")
        with mock.patch.dict(os.environ, {"TIR_CITY": "gonabad"}):
            self.assertEqual(prayer.default_city().key, "gonabad")


if __name__ == "__main__":
    unittest.main()
