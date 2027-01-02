"""``tir prompt --print TOOL``: the lines that put today's date in the prompt of a shell.

``tir prompt`` itself prints a short date such as "12 Dey" (or "۱۲ دی" with ``tir config language
fa``) from the facts saved for the day, in a few milliseconds of Python. The lines below run it
once a day and keep the result, except in Starship, whose custom modules run their command at
every prompt.
"""

from __future__ import annotations

TOOLS = ("starship", "oh-my-posh", "powershell", "bash", "zsh", "fish")

STARSHIP = """\
# tir: today's date in the prompt of Starship; add to ~/.config/starship.toml
[custom.tir]
command = "tir prompt"
when = true
format = "[$output]($style) "
style = "bold cyan"
"""

OH_MY_POSH = """\
# tir: today's date in the prompt of Oh My Posh, in two steps.
# 1. Add this segment to a block of your theme (JSON):
#      { "type": "text", "style": "plain", "foreground": "#7dcfff",
#        "template": "{{ if .Env.TIR_DATE }}{{ .Env.TIR_DATE }} {{ end }}" }
# 2. Let your shell set TIR_DATE once a day, after the line that starts Oh My Posh:
#    PowerShell ($PROFILE):
function Set-TirContext([bool]$originalStatus) {
    $day = (Get-Date).Date
    if ($global:tirDay -ne $day) { $env:TIR_DATE = tir prompt; $global:tirDay = $day }
}
New-Alias -Name 'Set-PoshContext' -Value 'Set-TirContext' -Scope Global -Force
#    bash or zsh (~/.bashrc or ~/.zshrc):
#      set_poshcontext() {
#          local day; day=$(date +%F)
#          if [ "$__tir_day" != "$day" ]; then export TIR_DATE="$(tir prompt)"; __tir_day=$day; fi
#      }
#    fish (~/.config/fish/config.fish):
#      function set_poshcontext
#          set -l day (date +%F)
#          if test "$__tir_day" != "$day"; set -gx TIR_DATE (tir prompt); set -g __tir_day $day; end
#      end
"""

POWERSHELL = """\
# tir: today's date before the prompt of PowerShell. Add to $PROFILE, above the lines of
# "tir setup" (# >>> tir >>>), so that the greeting keeps it.
$global:tirPromptBase = $function:prompt
function global:prompt {
    $day = (Get-Date).Date
    if ($global:tirDay -ne $day) { $global:tirDate = tir prompt; $global:tirDay = $day }
    "$global:tirDate " + (& $global:tirPromptBase)
}
"""

BASH = """\
# tir: today's date before the prompt of bash; add to ~/.bashrc, after the line that sets PS1
__tir_prompt() {
    local day; day=$(date +%F)
    if [ "$__tir_day" != "$day" ]; then __tir_date=$(tir prompt); __tir_day=$day; fi
}
PROMPT_COMMAND="__tir_prompt${PROMPT_COMMAND:+; $PROMPT_COMMAND}"
PS1='${__tir_date:+$__tir_date }'"$PS1"
"""

ZSH = """\
# tir: today's date before the prompt of zsh; add to ~/.zshrc, after the line that sets PROMPT
autoload -Uz add-zsh-hook
__tir_prompt() {
    local day=${(%):-%D{%F}}
    if [[ $__tir_day != $day ]]; then __tir_date=$(tir prompt); __tir_day=$day; fi
}
add-zsh-hook precmd __tir_prompt
setopt prompt_subst
PROMPT='${__tir_date:+$__tir_date }'"$PROMPT"
"""

FISH = """\
# tir: today's date before the prompt of fish; add to ~/.config/fish/config.fish
functions -q __tir_fish_prompt; or functions -c fish_prompt __tir_fish_prompt
function fish_prompt
    set -l day (date +%F)
    if test "$__tir_day" != "$day"
        set -g __tir_date (tir prompt)
        set -g __tir_day $day
    end
    echo -n "$__tir_date "
    __tir_fish_prompt
end
"""

SNIPPETS = {
    "starship": STARSHIP,
    "oh-my-posh": OH_MY_POSH,
    "powershell": POWERSHELL,
    "bash": BASH,
    "zsh": ZSH,
    "fish": FISH,
}


def snippet(tool: str) -> str:
    """The lines for a tool (see TOOLS); raises KeyError for an unknown one."""
    return SNIPPETS[tool.strip().lower()]
