import sys
import unittest
from unittest import mock

from tir import __main__ as entry


class EntryPointTest(unittest.TestCase):
    def run_main(self, *arguments, quick=None):
        with (
            mock.patch.object(sys, "argv", ["tir", *arguments]),
            mock.patch("tir.quick.main", return_value=quick) as quick_main,
            mock.patch("tir.cli.main", return_value=7) as full,
        ):
            status = entry.main()
        return status, quick_main, full

    def test_the_quick_greeting_comes_first(self):
        status, quick_main, full = self.run_main("greet", "--short", quick=0)
        self.assertEqual(status, 0)
        quick_main.assert_called_once_with(["--short"])
        full.assert_not_called()

    def test_the_full_program_when_nothing_is_saved(self):
        status, _, full = self.run_main("greet", quick=None)
        self.assertEqual(status, 7)
        full.assert_called_once()

    def test_other_commands(self):
        status, quick_main, _ = self.run_main("cal")
        self.assertEqual(status, 7)
        quick_main.assert_not_called()


if __name__ == "__main__":
    unittest.main()
