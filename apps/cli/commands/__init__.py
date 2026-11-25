"""CLI subcommand registry and HTTP helper utilities for ``agent`` commands."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from typing import TextIO

from apps.cli.commands import (
    completion,
    config,
    files,
    keys,
    login,
    schedules,
    skills,
    tasks,
    update,
)

CommandHandler = Callable[[argparse.Namespace, TextIO], int]


def build_commands_parser() -> argparse.ArgumentParser:
    """Build the top-level subcommand parser for ``agent``."""
    parser = argparse.ArgumentParser(prog="agent", description="Manus / Iris CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    login.register_parser(subparsers)
    tasks.register_parser(subparsers)
    files.register_parser(subparsers)
    keys.register_parser(subparsers)
    schedules.register_parser(subparsers)
    skills.register_parser(subparsers)
    config.register_parser(subparsers)
    completion.register_parser(subparsers)
    update.register_parser(subparsers)
    return parser


def dispatch_command(
    argv: Sequence[str] | None = None,
    *,
    stream: TextIO | None = None,
) -> int:
    """Parse ``argv`` and execute the matching CLI subcommand."""
    out = stream if stream is not None else sys.stdout
    parser = build_commands_parser()
    ns = parser.parse_args(list(argv) if argv is not None else None)
    handler: CommandHandler | None = getattr(ns, "handler", None)
    if handler is None:
        parser.print_help(out)
        return 2
    return handler(ns, out)


__all__ = [
    "build_commands_parser",
    "completion",
    "config",
    "dispatch_command",
    "files",
    "keys",
    "login",
    "schedules",
    "skills",
    "tasks",
    "update",
]
