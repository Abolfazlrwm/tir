import codecs
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tir import shells

P10K = (
    "# Enable Powerlevel10k instant prompt.\n"
    'if [[ -r "${XDG_CACHE_HOME:-$HOME/.cache}/p10k-instant-prompt-${(%):-%n}.zsh" ]]; then\n'
    '  source "${XDG_CACHE_HOME:-$HOME/.cache}/p10k-instant-prompt-${(%):-%n}.zsh"\n'
    "fi\n"
)


class SnippetTest(unittest.TestCase):
    def test_posix(self):
        lines = shells.snippet("bash", ["tir"])
        self.assertEqual((lines[0], lines[-1]), (shells.BEGIN, shells.END))
        self.assertIn(
            "case $- in *i*) if [ -t 1 ] && command -v tir >/dev/null 2>&1; then tir greet; fi ;; esac", lines
        )
        program = shells.snippet("zsh", ["/opt/my tir/python", "-m", "tir"])
        self.assertIn("[ -x '/opt/my tir/python' ]", program[3])
        self.assertIn("'/opt/my tir/python' -m tir greet", program[3])

    def test_powershell(self):
        text = "\n".join(shells.snippet("powershell", ["tir"]))
        self.assertIn("[Console]::IsOutputRedirected", text)
        self.assertIn("Get-Command tir -CommandType Application", text)
        self.assertIn("        tir greet", text)
        program = "\n".join(shells.snippet("pwsh", ["C:\\Tools\\O'Brien\\tir.exe"]))
        self.assertIn("Test-Path -LiteralPath 'C:\\Tools\\O''Brien\\tir.exe'", program)
        self.assertIn("& 'C:\\Tools\\O''Brien\\tir.exe' greet", program)

    def test_fish(self):
        lines = shells.snippet("fish", ["tir"])
        self.assertIn("function fish_greeting", lines)
        self.assertIn("    if test -t 1; and type -q tir", lines)
        self.assertIn("test -x '/usr/bin/python3'", "\n".join(shells.snippet("fish", ["/usr/bin/python3", "x.pyz"])))


class FilesTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.folder = Path(self.directory.name)

    def target(self, shell, name):
        return shells.Target(shell, self.folder / name)

    def test_add_update_remove(self):
        target = self.target("bash", ".bashrc")
        target.path.write_text("export EDITOR=vim\n", encoding="utf-8")
        self.assertEqual(shells.install(target, ["tir"]), "added")
        content = target.path.read_text(encoding="utf-8")
        self.assertEqual(content, "export EDITOR=vim\n\n" + "\n".join(shells.snippet("bash", ["tir"])) + "\n")
        self.assertTrue(shells.is_installed(target))
        self.assertEqual(shells.install(target, ["tir"]), "unchanged")
        self.assertEqual(shells.install(target, ["/usr/bin/tir"]), "updated")
        self.assertEqual(target.path.read_text(encoding="utf-8").count(shells.BEGIN), 1)
        self.assertTrue(shells.uninstall(target))
        self.assertEqual(target.path.read_text(encoding="utf-8"), "export EDITOR=vim\n")
        self.assertFalse(shells.uninstall(target))
        self.assertFalse(shells.is_installed(target))

    def test_a_file_made_by_tir_is_removed(self):
        target = self.target("zsh", "sub/.zshrc")
        self.assertEqual(shells.install(target, ["tir"]), "added")
        self.assertTrue(target.path.exists())
        shells.uninstall(target)
        self.assertFalse(target.path.exists())

    def test_encodings_and_line_endings(self):
        cases = (
            ("utf-16-le", codecs.BOM_UTF16_LE, "Set-Alias ll Get-ChildItem\r\n# Ünïcödé\r\n"),
            ("utf-8", codecs.BOM_UTF8, "Set-Alias ll Get-ChildItem\r\n# یادداشت\r\n"),
            ("latin-1", b"", "# caf\xe9 in a legacy code page\n"),
        )
        for encoding, bom, text in cases:
            with self.subTest(encoding=encoding):
                target = self.target("powershell", f"profile-{encoding}.ps1")
                original = bom + text.encode(encoding)
                target.path.write_bytes(original)
                shells.install(target, ["tir"])
                raw = target.path.read_bytes()
                self.assertTrue(raw.startswith(bom))
                content = raw[len(bom) :].decode(encoding)
                self.assertIn(shells.BEGIN, content)
                if "\r\n" in text:
                    self.assertNotIn("\n", content.replace("\r\n", ""))
                shells.uninstall(target)
                self.assertEqual(target.path.read_bytes(), original)

    def test_powerlevel10k(self):
        target = self.target("zsh", ".zshrc")
        target.path.write_text(P10K, encoding="utf-8")
        shells.install(target, ["tir"])
        self.assertTrue(target.path.read_text(encoding="utf-8").startswith(shells.BEGIN))
        shells.uninstall(target)
        self.assertEqual(target.path.read_text(encoding="utf-8"), P10K)

    def test_fish_has_a_file_of_its_own(self):
        target = self.target("fish", "fish/conf.d/tir.fish")
        self.assertEqual(shells.install(target, ["tir"]), "added")
        self.assertEqual(shells.install(target, ["tir"]), "unchanged")
        self.assertTrue(shells.is_installed(target))
        self.assertTrue(shells.uninstall(target))
        self.assertFalse(target.path.exists())
        self.assertFalse(shells.uninstall(target))


class DetectTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.home = Path(self.directory.name)
        for patch in (
            mock.patch.object(Path, "home", return_value=self.home),
            mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.home / ".config")}),
            mock.patch.object(shells.shutil, "which", return_value=None),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        os.environ.pop("ZDOTDIR", None)

    def test_named_shells(self):
        targets = shells.detect(["bash", "zsh", "fish", "pwsh"])  # PowerShell 7 is not installed
        self.assertEqual([target.shell for target in targets], ["bash", "zsh", "fish"])
        self.assertEqual(targets[2].path, self.home / ".config" / "fish" / "conf.d" / "tir.fish")

    @unittest.skipIf(os.name == "nt", "the shells of Linux and macOS")
    def test_shells_in_use(self):
        with (
            mock.patch.dict(os.environ, {"SHELL": "/usr/bin/zsh"}),
            mock.patch.object(shells, "_is_macos", return_value=False),
        ):
            self.assertEqual([target.shell for target in shells.detect()], ["zsh"])
            (self.home / ".bashrc").write_text("", encoding="utf-8")
            self.assertEqual([target.shell for target in shells.detect()], ["bash", "zsh"])

    def test_bash_on_macos(self):
        with mock.patch.object(shells, "_is_macos", return_value=True):
            self.assertEqual(shells.startup_file("bash"), self.home / ".bash_profile")
            (self.home / ".profile").write_text("", encoding="utf-8")
            self.assertEqual(shells.startup_file("bash"), self.home / ".profile")
            (self.home / ".bash_profile").write_text("", encoding="utf-8")
            self.assertEqual(shells.startup_file("bash"), self.home / ".bash_profile")

    def test_powershell_profile(self):
        profile = self.home / "Documents" / "PowerShell" / "Microsoft.PowerShell_profile.ps1"
        with (
            mock.patch.object(shells.shutil, "which", return_value="pwsh"),
            mock.patch.object(shells, "_ask_powershell", return_value=profile),
        ):
            self.assertEqual(shells.startup_file("pwsh"), profile)
        with (
            mock.patch.object(shells.shutil, "which", return_value="pwsh"),
            mock.patch.object(shells, "_ask_powershell", return_value=None),
        ):
            self.assertEqual(shells.startup_file("pwsh").name, "Microsoft.PowerShell_profile.ps1")


class ProgramTest(unittest.TestCase):
    def test_command(self):
        with mock.patch.object(shells.shutil, "which", return_value="/usr/local/bin/tir"):
            self.assertEqual(shells.command(), ["tir"])
        with (
            mock.patch.object(shells.shutil, "which", return_value=None),
            mock.patch.dict(os.environ, {"TIR_COMMAND": "/home/me/.local/bin/tir"}),
        ):
            self.assertEqual(shells.command(), ["/home/me/.local/bin/tir"])
        with mock.patch.object(shells.shutil, "which", return_value=None), mock.patch.dict(os.environ, {}):
            os.environ.pop("TIR_COMMAND", None)
            self.assertEqual(shells.command(), shells.this_program())

    def test_this_program(self):
        self.assertEqual(shells.this_program(), [sys.executable, "-m", "tir"])
        with mock.patch.object(sys, "frozen", True, create=True):
            self.assertEqual(shells.this_program(), [sys.executable])
        main = mock.Mock(__file__=os.path.join("apps", "tir.pyz", "__main__.py"))
        with mock.patch.dict(sys.modules, {"__main__": main}):
            self.assertEqual(shells.this_program(), [sys.executable, os.path.join("apps", "tir.pyz")])


class RealShellsTest(unittest.TestCase):
    """The lines of tir in the shells that are installed here."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.folder = Path(self.directory.name)
        # A stand-in for tir that prints a word.
        self.program = [sys.executable, "-c", "print('GREETING')"]

    def write(self, shell, name):
        path = self.folder / name
        shells.install(shells.Target(shell, path), self.program)
        return path

    def check(self, command):
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which("bash") and os.name != "nt", "bash is not installed")
    def test_bash(self):
        path = self.write("bash", ".bashrc")
        self.check(["bash", "-n", str(path)])
        self.assertEqual(self.interactive(["bash", "--rcfile", str(path), "-i", "-c", "true"]), (True, False))

    @unittest.skipUnless(shutil.which("zsh") and os.name != "nt", "zsh is not installed")
    def test_zsh(self):
        path = self.write("zsh", ".zshrc")
        self.check(["zsh", "-n", str(path)])
        environment = {**os.environ, "ZDOTDIR": str(self.folder)}
        self.assertEqual(self.interactive(["zsh", "-i", "-c", "true"], environment), (True, False))

    @unittest.skipUnless(shutil.which("fish") and os.name != "nt", "fish is not installed")
    def test_fish(self):
        path = self.write("fish", "tir.fish")
        self.check(["fish", "--no-execute", str(path)])

    @unittest.skipUnless(shutil.which("pwsh") or shutil.which("powershell.exe"), "PowerShell is not installed")
    def test_powershell(self):
        path = self.write("pwsh", "profile.ps1")
        executable = shutil.which("pwsh") or shutil.which("powershell.exe")
        script = f"[ScriptBlock]::Create((Get-Content -Raw -LiteralPath '{path}')) | Out-Null"
        self.check([executable, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script])
        # With its output captured, the profile prints nothing.
        result = subprocess.run(
            [executable, "-NoLogo", "-NoProfile", "-Command", f". '{path}'"], capture_output=True, text=True, timeout=60
        )
        self.assertEqual((result.returncode, "GREETING" in result.stdout), (0, False), result.stderr)

    def interactive(self, command, environment=None):
        """Whether the shell greets: in a terminal, and with its output captured."""
        import pty
        import select

        leader, follower = pty.openpty()
        process = subprocess.Popen(command, stdin=follower, stdout=follower, stderr=follower, env=environment)
        os.close(follower)
        # The output is read while the shell runs: macOS drops what is left when the terminal closes.
        chunks = []
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            ready, _, _ = select.select([leader], [], [], 0.1)
            if ready:
                try:
                    chunk = os.read(leader, 4096)
                except OSError:  # the terminal is closed
                    break
                if not chunk:
                    break
                chunks.append(chunk)
            elif process.poll() is not None:
                break
        process.wait(timeout=10)
        os.close(leader)
        in_terminal = b"GREETING" in b"".join(chunks)
        captured = subprocess.run(command, capture_output=True, text=True, env=environment, timeout=60)
        return in_terminal, "GREETING" in captured.stdout


if __name__ == "__main__":
    unittest.main()
