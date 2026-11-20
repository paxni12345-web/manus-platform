"""CLI application package for local execution and live terminal event streaming.

Callers: Developer CLI entrypoint (apps/cli/main.py) and scripts/replay_task.py.
Constraints: Re-exports render helpers without initializing runtime settings on import.
"""

from __future__ import annotations

from apps.cli.render import (
    TerminalEventRenderer,
    format_event_text,
    render_event,
    render_event_to_str,
)

__all__ = [
    "TerminalEventRenderer",
    "format_event_text",
    "render_event",
    "render_event_to_str",
]
