"""``tir completion``: commands, options and values completed with the Tab key.

``tir setup`` installs it for PowerShell, bash, zsh and fish; ``tir completion SHELL`` prints the
script to install by hand. The words come from the command line parser of tir itself.
"""

from __future__ import annotations

import argparse
import contextlib
from pathlib import Path

from . import config, prayer
from .model import SOLAR_MONTHS

SHELLS = ("powershell", "bash", "zsh", "fish")
OCCASIONS = ("nowruz", "yalda")
HEADER = "Completion of tir with the Tab key: https://github.com/Abolfazlrwm/tir"


def _options(parser: argparse.ArgumentParser) -> list[str]:
    return [name for action in parser._actions for name in action.option_strings if action.help != argparse.SUPPRESS]


def _commands(parser: argparse.ArgumentParser) -> argparse._SubParsersAction:  # type: ignore[type-arg]
    return next(action for action in parser._actions if isinstance(action, argparse._SubParsersAction))


def words(parser: argparse.ArgumentParser) -> dict[str, list[str]]:
    """The words that can follow each command, and tir itself ("")."""
    commands = _commands(parser)
    primary = [action.dest for action in commands._choices_actions]
    cities = [city.key for city in prayer.CITIES]
    values = {
        "cal": [name.lower() for name in SOLAR_MONTHS],
        "azan": cities,
        "live": cities,
        "greet": cities,
        "browse": cities,
        "setup": ["powershell", "pwsh", "bash", "zsh", "fish"],
        "events": ["add", "remove", "import"],
        "notify": ["status", "install", "remove", "test", "watch"],
        "until": list(OCCASIONS),
        "config": [setting.key for setting in config.SETTINGS],
        "completion": list(SHELLS),
    }
    result = {"": [*primary, *_options(parser)]}
    for name, subparser in commands.choices.items():
        main = next(
            (action.dest for action in commands._choices_actions if subparser is commands.choices[action.dest]), name
        )
        result[name] = [*values.get(main, []), *_options(subparser)]
    return result


def setting_values() -> dict[str, list[str]]:
    """The values of each setting of tir config."""
    result = {setting.key: list(setting.choices) for setting in config.SETTINGS if setting.choices}
    result["city"] = [city.key for city in prayer.CITIES]
    return result


def _words(items: list[str]) -> str:
    return " ".join(items)


def bash(parser: argparse.ArgumentParser) -> str:
    """The completion for bash; zsh uses it too."""
    cases = []
    for name, items in words(parser).items():
        if name in ("config", "settings"):
            continue
        cases.append(f'        {name or chr(34) * 2}) words="{_words(items)}" ;;')
    settings = [f'                {key}) words="{_words(items)}" ;;' for key, items in setting_values().items()]
    keys = words(parser)["config"]
    return "\n".join(
        [
            f"# {HEADER}",
            "_tir() {",
            '    local current="${COMP_WORDS[COMP_CWORD]}" previous="${COMP_WORDS[COMP_CWORD-1]}"',
            '    local command="" word words',
            '    for word in "${COMP_WORDS[@]:1:COMP_CWORD-1}"; do',
            '        case "$word" in',
            "            -*) ;;",
            '            *) command="$word"; break ;;',
            "        esac",
            "    done",
            '    case "$command" in',
            "        config|settings)",
            '            case "$previous" in',
            *settings,
            f'                *) words="{_words(keys)}" ;;',
            "            esac ;;",
            *cases,
            '        *) words="" ;;',
            "    esac",
            '    COMPREPLY=($(compgen -W "$words" -- "$current"))',
            "}",
            "complete -F _tir tir",
            "",
        ]
    )


def zsh(parser: argparse.ArgumentParser) -> str:
    """The completion for zsh: the one of bash, set up once the completion system of zsh is loaded."""
    body = "\n".join("    " + line if line else "" for line in bash(parser).splitlines()[1:])
    return "\n".join(
        [
            f"# {HEADER}",
            "_tir_completion() {",
            "    (( $+functions[compdef] )) || return 0",
            "    autoload -U +X bashcompinit && bashcompinit",
            body.rstrip(),
            "    add-zsh-hook -d precmd _tir_completion",
            "}",
            "autoload -Uz add-zsh-hook",
            "add-zsh-hook precmd _tir_completion",
            "",
        ]
    )


def _fish_quote(text: str) -> str:
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def fish(parser: argparse.ArgumentParser) -> str:
    commands = _commands(parser)
    lines = [f"# {HEADER}", "complete -c tir -f", f"set -l tir_commands {' '.join(commands.choices)}"]
    for action in commands._choices_actions:
        description = _fish_quote(str(action.help or ""))
        lines.append(
            f'complete -c tir -n "not __fish_seen_subcommand_from $tir_commands" -a {action.dest} -d {description}'
        )
    lines.append(
        'complete -c tir -n "not __fish_seen_subcommand_from $tir_commands" -a ' + _fish_quote(_words(_options(parser)))
    )
    everything = words(parser)
    keys = " ".join(setting.key for setting in config.SETTINGS)
    for name in commands.choices:
        if everything.get(name):
            condition = f"__fish_seen_subcommand_from {name}"
            if name in ("config", "settings"):  # the keys, until one is given; then its values
                condition += f"; and not __fish_seen_subcommand_from {keys}"
            lines.append(f'complete -c tir -n "{condition}" -a {_fish_quote(_words(everything[name]))}')
    for key, items in setting_values().items():
        condition = f"__fish_seen_subcommand_from config settings; and __fish_seen_subcommand_from {key}"
        lines.append(f'complete -c tir -n "{condition}" -a {_fish_quote(_words(items))}')
    return "\n".join(lines) + "\n"


def _powershell_list(items: list[str]) -> str:
    return "@(" + ", ".join("'" + item.replace("'", "''") + "'" for item in items) + ")"


def powershell(parser: argparse.ArgumentParser) -> str:
    table = "\n".join(f"        '{name}' = {_powershell_list(items)}" for name, items in words(parser).items())
    settings = "\n".join(f"        '{key}' = {_powershell_list(items)}" for key, items in setting_values().items())
    return "\n".join(
        [
            f"# {HEADER}",
            "Register-ArgumentCompleter -Native -CommandName tir -ScriptBlock {",
            "    param($wordToComplete, $commandAst, $cursorPosition)",
            "    $words = @($commandAst.CommandElements | Select-Object -Skip 1 | ForEach-Object { $_.ToString() })",
            "    if ($wordToComplete -and $words.Count) {",
            "        $words = @($words | Select-Object -First ($words.Count - 1))",
            "    }",
            "    $command = @($words | Where-Object { $_ -notlike '-*' })[0]",
            "    $previous = if ($words.Count) { $words[-1] } else { '' }",
            "    $table = @{",
            table,
            "    }",
            "    $settings = @{",
            settings,
            "    }",
            "    if (-not $command) { $candidates = $table[''] }",
            "    elseif ($command -in 'config', 'settings' -and $settings.ContainsKey($previous)) {",
            "        $candidates = $settings[$previous]",
            "    }",
            "    elseif ($table.ContainsKey($command)) { $candidates = $table[$command] }",
            "    else { $candidates = @() }",
            '    $candidates | Where-Object { $_ -like "$wordToComplete*" } | ForEach-Object {',
            "        [System.Management.Automation.CompletionResult]::new($_, $_, 'ParameterValue', $_)",
            "    }",
            "}",
            "",
        ]
    )


def script(shell: str, parser: argparse.ArgumentParser) -> str:
    """The completion script of a shell (pwsh uses the one of powershell)."""
    shell = "powershell" if shell == "pwsh" else shell
    if shell == "powershell":
        return powershell(parser)
    if shell == "bash":
        return bash(parser)
    if shell == "zsh":
        return zsh(parser)
    if shell == "fish":
        return fish(parser)
    raise ValueError(f"unknown shell {shell!r}")


def file(shell: str) -> Path:
    """Where tir setup writes the completion of a shell."""
    if shell == "fish":
        import os

        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        return base / "fish" / "completions" / "tir.fish"
    name = {
        "powershell": "completion.ps1",
        "pwsh": "completion.ps1",
        "bash": "completion.bash",
        "zsh": "completion.zsh",
    }
    return config.config_dir() / name[shell]


def install(shell: str, parser: argparse.ArgumentParser) -> Path:
    path = file(shell)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(script(shell, parser), encoding="utf-8", newline="\n")
    return path


def uninstall(shell: str) -> None:
    with contextlib.suppress(FileNotFoundError):
        file(shell).unlink()
