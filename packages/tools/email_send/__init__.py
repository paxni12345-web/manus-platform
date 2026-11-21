"""Export EmailSendTool and its schema metadata."""

from __future__ import annotations

from packages.tools.email_send.schema import MAX_RECIPIENTS, TOOL_SPEC, EmailSendArgs
from packages.tools.email_send.tool import EmailSenderPort, EmailSendTool

__all__ = [
    "MAX_RECIPIENTS",
    "TOOL_SPEC",
    "EmailSendArgs",
    "EmailSenderPort",
    "EmailSendTool",
]
