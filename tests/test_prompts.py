import unittest

from tir import prompts


class PromptsTest(unittest.TestCase):
    def test_snippets(self):
        for tool in prompts.TOOLS:
            self.assertIn("tir prompt", prompts.snippet(tool), tool)
        self.assertIn("[custom.tir]", prompts.snippet("Starship"))
        self.assertIn("Set-PoshContext", prompts.snippet("oh-my-posh"))
        self.assertIn("{{ .Env.TIR_DATE }}", prompts.snippet("oh-my-posh"))
        self.assertIn("PROMPT_COMMAND", prompts.snippet("bash"))
        self.assertIn("add-zsh-hook precmd", prompts.snippet("zsh"))
        self.assertIn("functions -c fish_prompt", prompts.snippet("fish"))
        with self.assertRaises(KeyError):
            prompts.snippet("tcsh")


if __name__ == "__main__":
    unittest.main()
