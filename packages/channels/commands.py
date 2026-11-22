"""Universal slash command parser across all external channels.

Callers: Gateway and channel_worker.
Constraints: Supports /new, /status, /cancel, /help, /link, /unlink, /lang.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ChannelCommandKind(StrEnum):
    """Canonical channel slash commands."""

    new = "new"
    status = "status"
    cancel = "cancel"
    help = "help"
    link = "link"
    unlink = "unlink"
    lang = "lang"


@dataclass(frozen=True, slots=True)
class ParsedCommand:
    """Parsed slash command and its optional argument string."""

    kind: ChannelCommandKind
    arg: str = ""


_COMMAND_HELP = (
    "Available commands:\n"
    "/new [prompt] - Start a new task\n"
    "/status - Check current task status\n"
    "/cancel - Cancel running task\n"
    "/link <code> - Link account\n"
    "/unlink - Unlink account\n"
    "/lang <th|en> - Switch language\n"
    "/help - Show this help"
)


def parse_command(text: str) -> ParsedCommand | None:
    """Parse a slash command from message text, or return None if normal text."""
    stripped = text.strip()
    if not stripped.startswith("/"):
        return None
    head, _, rest = stripped.partition(" ")
    cmd_token = head[1:].split("@", 1)[0].lower()
    try:
        kind = ChannelCommandKind(cmd_token)
    except ValueError:
        return None
    return ParsedCommand(kind=kind, arg=rest.strip())


def format_help_text() -> str:
    """Return canonical help text for /help."""
    return _COMMAND_HELP


__all__ = ["ChannelCommandKind", "ParsedCommand", "format_help_text", "parse_command"]
