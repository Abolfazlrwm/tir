import os
import unicodedata
import unittest
from unittest import mock

from tir import persian


def names(text):
    return [
        unicodedata.name(character).replace("ARABIC LETTER ", "").replace("ARABIC LIGATURE ", "") for character in text
    ]


class ShapeTest(unittest.TestCase):
    def test_forms_come_from_unicode(self):
        self.assertEqual(persian.forms("\u0628"), ("\ufe8f", "\ufe90", "\ufe91", "\ufe92"))  # beh
        self.assertEqual(persian.forms("\u06a9")[2], "\ufb90")  # keheh, initial
        self.assertEqual(persian.forms("\u0627")[2:], ("", ""))  # alef joins on one side only
        self.assertIsNone(persian.forms("a"))

    def test_joining(self):
        self.assertEqual(
            names(persian.shape("\u0633\u0644\u0627\u0645")),  # salam: lam and alef make one letter
            ["SEEN INITIAL FORM", "LAM WITH ALEF FINAL FORM", "MEEM ISOLATED FORM"],
        )
        self.assertEqual(
            names(persian.shape("\u067e\u0646\u062c\u200c\u0634\u0646\u0628\u0647")),  # panj-shanbeh
            [
                "PEH INITIAL FORM",
                "NOON MEDIAL FORM",
                "JEEM FINAL FORM",
                "SHEEN INITIAL FORM",
                "NOON MEDIAL FORM",
                "BEH MEDIAL FORM",
                "HEH FINAL FORM",
            ],
        )
        self.assertEqual(names(persian.shape("\u062f\u0631")), ["DAL ISOLATED FORM", "REH ISOLATED FORM"])
        self.assertEqual(
            names(persian.shape("\u0628\u0621\u0628")),
            ["BEH ISOLATED FORM", "HAMZA ISOLATED FORM", "BEH ISOLATED FORM"],
        )

    def test_visual_order(self):
        salam = persian.shape("\u0633\u0644\u0627\u0645")
        self.assertEqual(persian.visual("\u0633\u0644\u0627\u0645"), salam[::-1])
        # numbers and Latin words keep their order; the pieces go from right to left
        line = persian.visual("\u0646\u0648\u0631\u0648\u0632 \u06f1\u06f4\u06f0\u06f6 time.ir")
        self.assertTrue(line.startswith("time.ir "))
        self.assertIn("\u06f1\u06f4\u06f0\u06f6", line)
        self.assertEqual(persian.visual("(\u0628)"), "(" + persian.shape("\u0628") + ")")
        self.assertEqual(
            persian.visual("\u0633\u0627\u0639\u062a 05:14"), "05:14 " + persian.shape("\u0633\u0627\u0639\u062a")[::-1]
        )

    def test_marks(self):
        text = "\u062f\u0650\u0644"  # del, with a kasra
        self.assertNotIn("\u0650", persian.visual(text))
        self.assertIn("\u0650", persian.visual(text, marks=True))
        self.assertEqual(persian.width("\u062f\u0650\u0644\u200c"), 2)

    def test_display(self):
        self.assertEqual(persian.display("Mab'ath", "visual"), "Mab'ath")
        self.assertEqual(persian.display("\u0645\u0628\u0639\u062b", "logical"), "\u0645\u0628\u0639\u062b")
        self.assertNotEqual(persian.display("\u0645\u0628\u0639\u062b", "visual"), "\u0645\u0628\u0639\u062b")

    def test_terminal_mode(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(persian.terminal_mode(), "visual")
            self.assertEqual(persian.terminal_mode("logical"), "logical")
        with mock.patch.dict(os.environ, {"VTE_VERSION": "7600"}, clear=True):
            self.assertEqual(persian.terminal_mode(), "logical")
            self.assertEqual(persian.terminal_mode("visual"), "visual")
        with mock.patch.dict(os.environ, {"TIR_PERSIAN": "logical"}, clear=True):
            self.assertEqual(persian.terminal_mode("visual"), "logical")


if __name__ == "__main__":
    unittest.main()
