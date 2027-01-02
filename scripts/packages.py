"""Writes the package files of a release: Scoop, Homebrew, the AUR and winget.

    python scripts/packages.py VERSION FOLDER     FOLDER has the files of the release
    python scripts/packages.py VERSION --hashes ZIP PYZ SDIST

The release workflow runs it once the files of a release are published, and commits the result.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPOSITORY = "https://github.com/Abolfazlrwm/tir"
DOWNLOADS = REPOSITORY + "/releases/download/v{version}/"
DESCRIPTION = "Iran's calendar in your terminal: Jalali, Gregorian and Hijri dates, holidays, prayer times"
HOMEPAGE = "https://abolfazlrwm.github.io/tir/"
MAINTAINER = "Abolfazl Ranjbaran <206173650+Abolfazlrwm@users.noreply.github.com>"
WINGET_ID = "Abolfazlrwm.tir"
WINGET_SCHEMA = "1.10.0"


def python_version(version: str) -> str:
    """The version as Python writes it in file names: 27.01.02.3 -> 27.1.2.3."""
    return ".".join(str(int(part)) for part in version.split("."))


def scoop(version: str, zip_hash: str) -> str:
    download = DOWNLOADS + "tir-windows-x64.zip"
    manifest = {
        "version": version,
        "description": DESCRIPTION,
        "homepage": HOMEPAGE,
        "license": "BSD-3-Clause",
        "notes": "Be greeted in every new terminal: tir setup",
        "architecture": {"64bit": {"url": download.format(version=version), "hash": zip_hash}},
        "bin": "tir.exe",
        "checkver": {"github": REPOSITORY},
        "autoupdate": {"architecture": {"64bit": {"url": download.format(version="$version")}}},
    }
    return json.dumps(manifest, indent=4) + "\n"


def homebrew(version: str, pyz_hash: str) -> str:
    url = (DOWNLOADS + "tir.pyz").format(version=version)
    return f"""\
# The Homebrew formula of tir, written by scripts/packages.py for each release.
#   brew tap abolfazlrwm/tir https://github.com/Abolfazlrwm/tir
#   brew install abolfazlrwm/tir/tir
class Tir < Formula
  desc "{DESCRIPTION}"
  homepage "{HOMEPAGE}"
  url "{url}"
  version "{version}"
  sha256 "{pyz_hash}"
  license "BSD-3-Clause"

  depends_on "python@3.13"

  def install
    libexec.install "tir.pyz"
    # TIR_COMMAND: tir setup writes this stable command in the startup files of the shells.
    (bin/"tir").write <<~SH
      #!/bin/sh
      export TIR_COMMAND="#{{opt_bin}}/tir"
      exec "#{{Formula["python@3.13"].opt_bin}}/python3.13" "#{{opt_libexec}}/tir.pyz" "$@"
    SH
    chmod 0755, bin/"tir"
  end

  def caveats
    <<~EOS
      To be greeted in every new terminal, run:
        tir setup
    EOS
  end

  test do
    assert_match version.to_s, shell_output("#{{bin}}/tir --version")
    system bin/"tir", "--offline", "-q", "-H", "-C"
  end
end
"""


def pkgbuild(version: str, sdist_hash: str) -> str:
    return f"""\
# Maintainer: {MAINTAINER}
# Written by scripts/packages.py of {REPOSITORY} for each release.
pkgname=tir
pkgver={version}
_pyver={python_version(version)}
pkgrel=1
pkgdesc="{DESCRIPTION}"
arch=('any')
url='{REPOSITORY}'
license=('BSD-3-Clause')
depends=('python')
makedepends=('python-build' 'python-installer' 'python-setuptools' 'python-wheel')
optdepends=('libnotify: desktop notifications')
source=("{REPOSITORY}/releases/download/v$pkgver/tir-$_pyver.tar.gz")
sha256sums=('{sdist_hash}')

build() {{
  cd "tir-$_pyver"
  python -m build --wheel --no-isolation
}}

check() {{
  cd "tir-$_pyver"
  PYTHONPATH="$PWD" python -m tir --version
}}

package() {{
  cd "tir-$_pyver"
  python -m installer --destdir="$pkgdir" dist/*.whl
  install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}}
"""


def srcinfo(version: str, sdist_hash: str) -> str:
    lines = [
        "pkgbase = tir",
        f"\tpkgdesc = {DESCRIPTION}",
        f"\tpkgver = {version}",
        "\tpkgrel = 1",
        f"\turl = {REPOSITORY}",
        "\tarch = any",
        "\tlicense = BSD-3-Clause",
        "\tmakedepends = python-build",
        "\tmakedepends = python-installer",
        "\tmakedepends = python-setuptools",
        "\tmakedepends = python-wheel",
        "\tdepends = python",
        "\toptdepends = libnotify: desktop notifications",
        f"\tsource = {REPOSITORY}/releases/download/v{version}/tir-{python_version(version)}.tar.gz",
        f"\tsha256sums = {sdist_hash}",
        "",
        "pkgname = tir",
        "",
    ]
    return "\n".join(lines)


def winget(version: str, zip_hash: str) -> dict[str, str]:
    """The three manifests of winget (version, installer, default locale), by file name."""

    def manifest(kind: str, body: list[str]) -> str:
        head = [
            f"# yaml-language-server: $schema=https://aka.ms/winget-manifest.{kind}.{WINGET_SCHEMA}.schema.json",
            f"PackageIdentifier: {WINGET_ID}",
            f"PackageVersion: {version}",
        ]
        tail = [f"ManifestType: {kind}", f"ManifestVersion: {WINGET_SCHEMA}", ""]
        return "\n".join(head + body + tail)

    url = (DOWNLOADS + "tir-windows-x64.zip").format(version=version)
    return {
        f"{WINGET_ID}.yaml": manifest("version", ["DefaultLocale: en-US"]),
        f"{WINGET_ID}.installer.yaml": manifest(
            "installer",
            [
                "InstallerType: zip",
                "NestedInstallerType: portable",
                "NestedInstallerFiles:",
                "- RelativeFilePath: tir.exe",
                "  PortableCommandAlias: tir",
                "Installers:",
                "- Architecture: x64",
                f"  InstallerUrl: {url}",
                f"  InstallerSha256: {zip_hash.upper()}",
            ],
        ),
        f"{WINGET_ID}.locale.en-US.yaml": manifest(
            "defaultLocale",
            [
                "PackageLocale: en-US",
                "Publisher: Abolfazl Ranjbaran",
                "PublisherUrl: https://github.com/Abolfazlrwm",
                f"PublisherSupportUrl: {REPOSITORY}/issues",
                "Author: Pouriya Jahanbakhsh, Abolfazl Ranjbaran",
                "PackageName: tir",
                f"PackageUrl: {HOMEPAGE}",
                "License: BSD-3-Clause",
                f"LicenseUrl: {REPOSITORY}/blob/main/LICENSE",
                f"ShortDescription: {_yaml(DESCRIPTION)}",
                "Description: "
                + _yaml(
                    "tir shows Iran's calendar in the terminal: today's Jalali, Gregorian and Hijri dates, the "
                    "official holidays of time.ir, prayer times, your own events and the moment of Nowruz; and it "
                    "greets you in every new terminal (tir setup)."
                ),
                "Moniker: tir",
                "Tags:",
                *(f"- {tag}" for tag in ("calendar", "jalali", "persian", "iran", "shamsi", "prayer-times", "cli")),
                f"ReleaseNotesUrl: {REPOSITORY}/releases/tag/v{version}",
            ],
        ),
    }


def _yaml(text: str) -> str:
    """A YAML string in double quotes."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_all(version: str, zip_hash: str, pyz_hash: str, sdist_hash: str) -> list[Path]:
    files = {
        ROOT / "bucket" / "tir.json": scoop(version, zip_hash),
        ROOT / "Formula" / "tir.rb": homebrew(version, pyz_hash),
        ROOT / "packaging" / "aur" / "PKGBUILD": pkgbuild(version, sdist_hash),
        ROOT / "packaging" / "aur" / ".SRCINFO": srcinfo(version, sdist_hash),
    }
    for name, content in winget(version, zip_hash).items():
        files[ROOT / "packaging" / "winget" / name] = content
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
    return list(files)


def main() -> None:
    arguments = sys.argv[1:]
    if len(arguments) == 5 and arguments[1] == "--hashes":
        version, _, zip_hash, pyz_hash, sdist_hash = arguments
    elif len(arguments) == 2:
        version, folder = arguments[0].lstrip("v"), Path(arguments[1])
        zip_hash = sha256(folder / "tir-windows-x64.zip")
        pyz_hash = sha256(folder / "tir.pyz")
        sdist_hash = sha256(folder / f"tir-{python_version(version)}.tar.gz")
    else:
        raise SystemExit(__doc__)
    for path in write_all(version.lstrip("v"), zip_hash.lower(), pyz_hash.lower(), sdist_hash.lower()):
        print(path.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
