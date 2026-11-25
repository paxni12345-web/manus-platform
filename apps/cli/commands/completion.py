"""Shell completion script generator (``agent completion bash|zsh|fish``)."""

from __future__ import annotations

import argparse
from typing import Any, TextIO

_CMDS = "login tasks files keys schedules skills config completion update"
_COMPLETIONS: dict[str, str] = {
    "bash": (
        "_agent_completions() {\n"
        '  local cur="${COMP_WORDS[COMP_CWORD]}"\n'
        f'  local cmds="{_CMDS}"\n'
        '  COMPREPLY=( $(compgen -W "$cmds" -- "$cur") )\n'
        "}\n"
        "complete -F _agent_completions agent\n"
    ),
    "zsh": (
        "#compdef agent\n"
        "_agent() {\n"
        "  local -a commands\n"
        f"  commands=({' '.join(repr(c) for c in _CMDS.split())})\n"
        "  _describe 'command' commands\n"
        "}\n"
        "compdef _agent agent\n"
    ),
    "fish": (
        "complete -c agent -f -n '__fish_use_subcommand' "
        "-a 'login tasks files keys schedules skills config completion update'\n"
    ),
}


def generate_completion(shell: str) -> str:
    """Return completion script text for ``bash``, ``zsh``, or ``fish``."""
    if shell not in _COMPLETIONS:
        raise ValueError(f"Unsupported shell: {shell!r}")
    return _COMPLETIONS[shell]


def register_parser(subparsers: Any) -> None:
    """Register ``agent completion`` subcommand."""
    p = subparsers.add_parser("completion", help="Generate shell completion script.")
    p.add_argument("shell", choices=("bash", "zsh", "fish"))
    p.set_defaults(handler=handle_completion)


def handle_completion(ns: argparse.Namespace, out: TextIO) -> int:
    """Write the requested shell completion script to ``out``."""
    out.write(generate_completion(str(ns.shell)))
    return 0
