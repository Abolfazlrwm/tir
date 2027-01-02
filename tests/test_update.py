import datetime
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from tir import update


class UpdateTest(unittest.TestCase):
    def test_versions(self):
        self.assertTrue(update.is_newer("27.01.03", "27.01.02.2"))
        self.assertTrue(update.is_newer("27.01.02.3", "27.01.02.2"))
        self.assertFalse(update.is_newer("27.01.02", "27.01.02.2"))
        self.assertFalse(update.is_newer("nonsense", "27.01.02"))
        self.assertEqual(
            update.wheel("27.01.02.3"),
            "https://github.com/Abolfazlrwm/tir/releases/download/v27.01.02.3/tir-27.1.2.3-py3-none-any.whl",
        )

    def test_latest(self):
        response = io.BytesIO(json.dumps({"tag_name": "v27.01.03"}).encode("utf-8"))
        with mock.patch("urllib.request.urlopen", return_value=response):
            self.assertEqual(update.latest(), "27.01.03")
        down = urllib.error.URLError("down")
        with mock.patch("urllib.request.urlopen", side_effect=down), self.assertRaises(update.UpdateError):
            update.latest()

    def test_remember(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ, {"TIR_CACHE_DIR": folder}):
            self.assertEqual(update.remembered(), "")
            update.remember("27.01.03", datetime.date(2027, 1, 2))
            self.assertEqual(update.remembered(), "27.01.03")

    def test_method(self):
        self.assertIn(update.method(), ("pip", "pipx"))
        with mock.patch.object(sys, "frozen", True, create=True):
            self.assertEqual(update.method(), "windows")
            self.assertEqual(update.command("27.01.03")[0], "powershell")
            with self.assertRaises(update.UpdateError):
                update.install("27.01.03")
            scoop = os.path.join("C:" + os.sep, "Users", "me", "scoop", "apps", "tir", "current", "tir.exe")
            with mock.patch.object(sys, "executable", scoop):
                self.assertEqual(update.method(), "scoop")
                self.assertEqual(update.command("27.01.03"), ["scoop", "update", "tir"])
                with self.assertRaisesRegex(update.UpdateError, "scoop update tir"):
                    update.install("27.01.03")
        main = mock.Mock(__file__=os.path.join("apps", "tir.pyz", "__main__.py"))
        with mock.patch.dict(sys.modules, {"__main__": main}):
            self.assertEqual(update.method(), "archive")
            self.assertEqual(update.archive(), Path("apps", "tir.pyz"))
        with mock.patch.object(sys, "prefix", os.path.join("home", ".local", "pipx", "venvs", "tir")):
            self.assertEqual(update.method(), "pipx")
            self.assertEqual(update.command("27.01.03")[:3], ["pipx", "install", "--force"])


class MethodTest(unittest.TestCase):
    def test_package_managers(self):
        main = mock.Mock(
            __file__=os.path.join("opt", "homebrew", "Cellar", "tir", "27.01.03", "libexec", "tir.pyz", "__main__.py")
        )
        with mock.patch.dict(sys.modules, {"__main__": main}):
            self.assertEqual(update.method(), "homebrew")
            self.assertEqual(update.command("27.01.03"), ["brew", "upgrade", "abolfazlrwm/tir/tir"])
        winget = os.path.join(
            "C:" + os.sep,
            "Users",
            "me",
            "AppData",
            "Local",
            "Microsoft",
            "WinGet",
            "Packages",
            "Abolfazlrwm.tir_Microsoft.Winget.Source_8wekyb3d8bbwe",
            "tir.exe",
        )
        with mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(sys, "executable", winget):
            self.assertEqual(update.method(), "winget")
            with self.assertRaisesRegex(update.UpdateError, "winget upgrade --id Abolfazlrwm.tir"):
                update.install("27.01.03")
        with mock.patch.object(update, "__file__", "/usr/lib/python3.13/site-packages/tir/update.py"):
            self.assertEqual(update.method(), "system")
            with self.assertRaisesRegex(update.UpdateError, "yay -Syu tir"):
                update.install("27.01.03")
        with mock.patch.object(update, "__file__", "/usr/local/lib/python3.13/dist-packages/tir/update.py"):
            self.assertEqual(update.method(), "pip")

    def test_pypi(self):
        from importlib import metadata

        with mock.patch.object(metadata, "distribution", return_value=object()):
            self.assertEqual(update.distribution(), "tir-calendar")
            self.assertEqual(update.command("27.01.03")[-3:], ["install", "--upgrade", "tir-calendar"])
        with mock.patch.object(metadata, "distribution", side_effect=metadata.PackageNotFoundError("tir-calendar")):
            self.assertEqual(update.distribution(), "tir")

    def test_check_due(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ, {"TIR_CACHE_DIR": folder}):
            today = datetime.date(2027, 1, 2)
            self.assertTrue(update.check_due(today))
            update.remember("27.01.02", today)
            self.assertFalse(update.check_due(today + datetime.timedelta(days=6)))
            self.assertTrue(update.check_due(today + datetime.timedelta(days=7)))


if __name__ == "__main__":
    unittest.main()
