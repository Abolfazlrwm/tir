import json
import runpy
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class ScoopTest(unittest.TestCase):
    def test_manifest(self):
        manifest = json.loads((ROOT / "bucket" / "tir.json").read_text(encoding="utf-8"))
        build = manifest["architecture"]["64bit"]
        self.assertEqual(
            build["url"],
            f"https://github.com/Abolfazlrwm/tir/releases/download/v{manifest['version']}/tir-windows-x64.zip",
        )
        self.assertRegex(build["hash"], "^[0-9a-f]{64}$")
        self.assertEqual(manifest["bin"], "tir.exe")
        # the manifest is the one that scripts/scoop.py writes
        script = runpy.run_path(str(ROOT / "scripts" / "scoop.py"))
        self.assertEqual(script["manifest"](manifest["version"], build["hash"]), manifest)


if __name__ == "__main__":
    unittest.main()
