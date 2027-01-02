import io
import json
import unittest
import urllib.error
from unittest import mock

from tir import fal
from tir.style import UNICODE_GLYPHS, Painter

FIRST = "\u0628\u0647 \u062f\u0648\u0631\u0650 \u0644\u0627\u0644\u0647"  # Be dowr-e laleh (with a kasra)
SECOND = "\u0628\u0647 \u0628\u0648\u06cc\u0650 \u06af\u064f\u0644"
ANSWER = {
    "title": "\u063a\u0632\u0644 \u0634\u0645\u0627\u0631\u0647\u0654 \u06f2\u06f7\u06f4",
    "fullUrl": "/hafez/ghazal/sh274",
    "verses": [
        {"vOrder": 2, "coupletIndex": 0, "versePosition": 1, "text": SECOND},
        {"vOrder": 1, "coupletIndex": 0, "versePosition": 0, "text": FIRST},
        {"vOrder": 3, "coupletIndex": 1, "versePosition": 0, "text": SECOND},
        {"vOrder": 4, "coupletIndex": 1, "versePosition": 1, "text": FIRST},
    ],
}


class FalTest(unittest.TestCase):
    def test_parse(self):
        ghazal = fal.parse(ANSWER)
        self.assertEqual(ghazal.couplets, [(FIRST, SECOND), (SECOND, FIRST)])
        self.assertEqual(ghazal.url, "https://ganjoor.net/hafez/ghazal/sh274")
        with self.assertRaises(fal.FalError):
            fal.parse({"verses": []})

    def test_logical_view(self):
        lines = fal.view(fal.parse(ANSWER), Painter(None, UNICODE_GLYPHS), width=80)
        self.assertIn(fal.TITLE, lines[0])
        self.assertTrue(lines[2].lstrip().startswith(FIRST))  # a right-to-left terminal puts it on the right
        self.assertTrue(lines[-1].endswith("https://ganjoor.net/hafez/ghazal/sh274"))

    def test_visual_view(self):
        paint = Painter(None, UNICODE_GLYPHS, persian="visual")
        lines = fal.view(fal.parse(ANSWER), paint, width=80)
        row = lines[2]
        self.assertNotIn("\u0650", row)  # short vowels are left out
        self.assertLess(row.index(paint.fa(SECOND)), row.index(paint.fa(FIRST)))  # the first hemistich on the right
        narrow = fal.view(fal.parse(ANSWER), paint, width=20)
        self.assertEqual(narrow[2].strip(), paint.fa(FIRST))

    def test_fetch(self):
        response = io.BytesIO(json.dumps(ANSWER).encode("utf-8"))
        with mock.patch("urllib.request.urlopen", return_value=response):
            self.assertEqual(len(fal.fetch().couplets), 2)
        down = urllib.error.URLError("down")
        with mock.patch("urllib.request.urlopen", side_effect=down), self.assertRaises(fal.FalError):
            fal.fetch()


if __name__ == "__main__":
    unittest.main()
