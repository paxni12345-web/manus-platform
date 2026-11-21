"""email_send tool: approval-gated email sending via ToolContext port.

Callers: ToolExecutor and agent_core dispatcher.
Constraints: NEVER imports packages/connectors or packages/agent_core directly.
Always pauses for approval unless ctx.extra['approved'] is True.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from packages.contracts.common import new_approval_id
from packages.contracts.errors import ErrorCode
from packages.contracts.tool import (
    PauseSignal,
    RiskLevel,
    ToolError,
    ToolResult,
    ToolSpec,
)
from packages.security.path_guard import DEFAULT_WORKSPACE_ROOT, resolve_in_workspace
from packages.tools.base import Tool, ToolContext
from packages.tools.email_send.schema import MAX_RECIPIENTS, TOOL_SPEC, EmailSendArgs


@runtime_checkable
class EmailSenderPort(Protocol):
    """Dependency-inversion port injected via ToolContext.extra['email_sender']."""

    async def send_email(
        self,
        *,
        to: list[str],
        subject: str,
        body: str,
        attachment_paths: list[Path],
    ) -> dict[str, Any]:
        """Send an email and return provider metadata (e.g. message_id)."""


class EmailSendTool(Tool):
    """Send email through user's connected account after mandatory approval."""

    args_model = EmailSendArgs
    args_schema = EmailSendArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for email_send."""
        return TOOL_SPEC

    async def run(self, args: EmailSendArgs, ctx: ToolContext) -> ToolResult:
        """Gate on approval, validate attachments, and dispatch via EmailSenderPort."""
        if len(args.to) > MAX_RECIPIENTS:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=f"Recipient count exceeds limit of {MAX_RECIPIENTS}.",
                    retryable=False,
                ),
            )

        recipients = [str(addr) for addr in args.to]
        root: str | Path = ctx.workspace_path or DEFAULT_WORKSPACE_ROOT
        attachment_paths: list[Path] = []
        for rel in args.attachments:
            resolved = resolve_in_workspace(rel, root)
            if not resolved.is_file():
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=ErrorCode.NOT_FOUND_FILE,
                        message=f"Attachment not found: {rel}",
                        retryable=False,
                    ),
                )
            attachment_paths.append(resolved)

        if not bool(ctx.extra.get("approved")):
            preview = (
                f"Send email to {', '.join(recipients)} | "
                f"Subject: {args.subject} | Body preview: {args.body[:160]}"
            )
            return ToolResult(
                ok=True,
                output={
                    "status": "approval_required",
                    "to": recipients,
                    "subject": args.subject,
                    "body_preview": args.body[:200],
                    "attachments": list(args.attachments),
                },
                pause_signal=PauseSignal(
                    reason="approval_required",
                    question=preview,
                    approval_id=new_approval_id(),
                    action="email_send",
                    risk=RiskLevel.high,
                ),
            )

        sender = ctx.extra.get("email_sender")
        if sender is None or not isinstance(sender, EmailSenderPort):
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message="No connected email_sender port provided in ToolContext.",
                    retryable=False,
                ),
            )

        receipt = await sender.send_email(
            to=recipients,
            subject=args.subject,
            body=args.body,
            attachment_paths=attachment_paths,
        )
        return ToolResult(
            ok=True,
            output={
                "status": "sent",
                "to": recipients,
                "subject": args.subject,
                "receipt": receipt,
            },
        )
