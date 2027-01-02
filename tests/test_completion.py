import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tir import cli, completion, config

PARSER = cli.build_parser()


class CompletionTest(unittest.TestCase):
    def test_words(self):
        words = completion.words(PARSER)
        self.assertIn("cal", words[""])
        self.assertIn("--version", words[""])
        self.assertNotIn("month", words[""])  # aliases are not offered
        self.assertIn("bahman", words["cal"])
        self.assertEqual(words["month"], words["cal"])
        self.assertIn("gonabad", words["azan"])
        self.assertNotIn("--refresh", words["greet"])  # hidden options are not offered
        self.assertIn("fish", words["setup"])
        self.assertIn("theme", words["config"])
        self.assertEqual(completion.setting_values()["theme"], ["default", "nord", "dracula", "gruvbox", "mono"])

    def test_scripts(self):
        self.assertIn("complete -F _tir tir", completion.script("bash", PARSER))
        self.assertIn("bashcompinit", completion.script("zsh", PARSER))
        self.assertIn("complete -c tir", completion.script("fish", PARSER))
        self.assertIn("Register-ArgumentCompleter -Native -CommandName tir", completion.script("pwsh", PARSER))
        with self.assertRaises(ValueError):
            completion.script("tcsh", PARSER)

    def test_files(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            mock.patch.dict(os.environ, {"TIR_CONFIG_DIR": folder, "XDG_CONFIG_HOME": folder}),
        ):
            config.forget()
            path = completion.install("bash", PARSER)
            self.assertEqual(path, Path(folder) / "completion.bash")
            self.assertTrue(path.read_text(encoding="utf-8").startswith("# Completion of tir"))
            self.assertEqual(completion.file("fish"), Path(folder) / "fish" / "completions" / "tir.fish")
            completion.uninstall("bash")
            completion.uninstall("bash")
            self.assertFalse(path.exists())

    @unittest.skipUnless(shutil.which("bash") and os.name != "nt", "bash is not installed")
    def test_bash_completes(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "completion.bash"
            script.write_text(completion.script("bash", PARSER), encoding="utf-8")
            probe = (
                f". {script}; "
                "COMP_WORDS=(tir ca); COMP_CWORD=1; _tir; echo ${COMPREPLY[@]}; "
                "COMP_WORDS=(tir config theme ''); COMP_CWORD=3; _tir; echo ${COMPREPLY[@]}"
            )
            result = subprocess.run(["bash", "-c", probe], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        first, second = result.stdout.splitlines()
        self.assertEqual(first, "cal")
        self.assertEqual(second.split(), ["default", "nord", "dracula", "gruvbox", "mono"])

    @unittest.skipUnless(shutil.which("zsh") and os.name != "nt", "zsh is not installed")
    def test_zsh_parses(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "completion.zsh"
            script.write_text(completion.script("zsh", PARSER), encoding="utf-8")
            result = subprocess.run(["zsh", "-n", str(script)], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which("fish") and os.name != "nt", "fish is not installed")
    def test_fish_completes(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "tir.fish"
            script.write_text(completion.script("fish", PARSER), encoding="utf-8")
            probe = (
                f"source {script}; complete -C 'tir bro'; echo ---; "
                "complete -C 'tir config theme '; echo ---; complete -C 'tir config st'"
            )
            result = subprocess.run(["fish", "-c", probe], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        browse, themes, keys = (
            [line.split("\t")[0] for line in part.strip().splitlines()] for part in result.stdout.split("---")
        )
        self.assertEqual(browse, ["browse"])
        self.assertEqual(sorted(themes), ["default", "dracula", "gruvbox", "mono", "nord"])  # not the keys again
        self.assertEqual(keys, ["style"])

    @unittest.skipUnless(shutil.which("pwsh") or shutil.which("powershell.exe"), "PowerShell is not installed")
    def test_powershell_completes(self):
        executable = shutil.which("pwsh") or shutil.which("powershell.exe")
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "completion.ps1"
            script.write_text(completion.script("powershell", PARSER), encoding="utf-8")
            probe = (
                f". '{script}'; "
                "(TabExpansion2 -inputScript 'tir ca' -cursorColumn 6).CompletionMatches.CompletionText -join ','; "
                "(TabExpansion2 -inputScript 'tir azan gona' -cursorColumn 13).CompletionMatches.CompletionText -join ','; "
                "(TabExpansion2 -inputScript 'tir config style ' -cursorColumn 17).CompletionMatches.CompletionText -join ','"
            )
            result = subprocess.run(
                [executable, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", probe],
                capture_output=True,
                text=True,
                timeout=120,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(lines[0], "cal")
        self.assertEqual(lines[1], "gonabad")
        self.assertEqual(lines[2], "modern,classic,compact")


if __name__ == "__main__":
    unittest.main()
