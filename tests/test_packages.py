import json
import runpy
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGES = runpy.run_path(str(ROOT / "scripts" / "packages.py"))


class PackagesTest(unittest.TestCase):
    """The package files in the repository are the ones that scripts/packages.py writes."""

    def setUp(self):
        self.scoop = json.loads((ROOT / "bucket" / "tir.json").read_text(encoding="utf-8"))
        self.version = self.scoop["version"]
        self.zip_hash = self.scoop["architecture"]["64bit"]["hash"]
        formula = (ROOT / "Formula" / "tir.rb").read_text(encoding="utf-8")
        self.pyz_hash = formula.split('sha256 "', 1)[1].split('"', 1)[0]
        build = (ROOT / "packaging" / "aur" / "PKGBUILD").read_text(encoding="utf-8")
        self.sdist_hash = build.split("sha256sums=('", 1)[1].split("'", 1)[0]

    def test_scoop(self):
        self.assertRegex(self.zip_hash, "^[0-9a-f]{64}$")
        self.assertEqual(
            PACKAGES["scoop"](self.version, self.zip_hash), (ROOT / "bucket" / "tir.json").read_text(encoding="utf-8")
        )
        self.assertIn(f"/v{self.version}/tir-windows-x64.zip", self.scoop["architecture"]["64bit"]["url"])

    def test_homebrew(self):
        formula = PACKAGES["homebrew"](self.version, self.pyz_hash)
        self.assertEqual(formula, (ROOT / "Formula" / "tir.rb").read_text(encoding="utf-8"))
        self.assertIn(f'version "{self.version}"', formula)
        self.assertIn("TIR_COMMAND", formula)

    def test_aur(self):
        self.assertEqual(PACKAGES["python_version"]("27.01.02.3"), "27.1.2.3")
        for name, function in ((".SRCINFO", "srcinfo"), ("PKGBUILD", "pkgbuild")):
            expected = PACKAGES[function](self.version, self.sdist_hash)
            self.assertEqual(expected, (ROOT / "packaging" / "aur" / name).read_text(encoding="utf-8"))
        srcinfo = (ROOT / "packaging" / "aur" / ".SRCINFO").read_text(encoding="utf-8")
        self.assertIn(f"\tpkgver = {self.version}\n", srcinfo)

    def test_winget(self):
        manifests = PACKAGES["winget"](self.version, self.zip_hash)
        self.assertEqual(len(manifests), 3)
        for name, content in manifests.items():
            self.assertEqual(content, (ROOT / "packaging" / "winget" / name).read_text(encoding="utf-8"))
            self.assertIn(f"PackageVersion: {self.version}\n", content)
        installer = manifests["Abolfazlrwm.tir.installer.yaml"]
        self.assertIn(f"InstallerSha256: {self.zip_hash.upper()}\n", installer)
        self.assertIn("PortableCommandAlias: tir", installer)


if __name__ == "__main__":
    unittest.main()
