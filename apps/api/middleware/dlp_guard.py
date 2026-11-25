"""API boundary DLP guard for user prompts and file uploads.

Callers: apps.api input/upload handlers and dlp_guard unit tests.
Constraints: Evaluates DLP policy BEFORE DB persistence; blocks on DlpAction.block.
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from apps.api.routers.dlp import scan_text_with_policy
from packages.contracts.enterprise import DlpAction, DlpPolicy, DlpScanPoint
from packages.contracts.errors import AppError, ErrorCode


def enforce_dlp_before_persist(
    *,
    text: str,
    policy: DlpPolicy,
    scan_point: DlpScanPoint,
) -> str:
    """Scan `text` against `policy`; raise AppError on block or redact on redact."""
    findings = scan_text_with_policy(text, policy, scan_point)
    if any(f.action == DlpAction.block for f in findings):
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "Request blocked by organization DLP policy.",
            details={"matched_rules": [f.rule_id for f in findings]},
        )
    if any(f.action == DlpAction.redact for f in findings):
        redacted = text
        for f in sorted(findings, key=lambda x: x.start_offset, reverse=True):
            if f.action == DlpAction.redact:
                redacted = (
                    redacted[: f.start_offset]
                    + f.redacted_preview
                    + redacted[f.end_offset :]
                )
        return redacted
    return text


class DlpGuardMiddleware(BaseHTTPMiddleware):
    """Middleware scanning JSON request bodies at API boundary before route handlers."""

    def __init__(
        self,
        app: Any,
        *,
        policy_lookup: Callable[[str], DlpPolicy | None],
        scan_point: DlpScanPoint = DlpScanPoint.user_prompt,
    ) -> None:
        super().__init__(app)
        self._lookup = policy_lookup
        self._scan_point = scan_point

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Block requests matching a DLP block rule before handler/DB persistence."""
        org_id = request.headers.get("X-Org-Id")
        if not org_id or request.method not in {"POST", "PUT", "PATCH"}:
            return await call_next(request)
        policy = self._lookup(org_id)
        if policy is None or not policy.rules:
            return await call_next(request)
        raw = await request.body()
        if not raw:
            return await call_next(request)
        try:
            text = json.dumps(json.loads(raw.decode("utf-8")))
        except (ValueError, UnicodeDecodeError):
            text = raw.decode("utf-8", errors="ignore")
        try:
            enforce_dlp_before_persist(
                text=text, policy=policy, scan_point=self._scan_point
            )
        except AppError as exc:
            return JSONResponse(
                status_code=403,
                content={"error": {"code": exc.code.value, "message": exc.message}},
            )
        return await call_next(request)


__all__ = ["DlpGuardMiddleware", "enforce_dlp_before_persist"]
