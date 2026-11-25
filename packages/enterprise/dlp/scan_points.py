"""Scan point router covering all six pipeline DLP interception stages."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from packages.contracts.enterprise import DlpPolicy, DlpScanPoint
from packages.enterprise.dlp.engine import DlpEngine, DlpScanResult


class DlpScanPointRouter:
    """Dispatches each pipeline scan point to the shared DlpEngine."""

    def __init__(self, engine: DlpEngine | None = None) -> None:
        self._engine = engine or DlpEngine()

    def scan_user_prompt(
        self, prompt: str, policy: DlpPolicy, *, user_id: str | None = None
    ) -> DlpScanResult:
        """Scan incoming user prompt text."""
        return self._engine.scan(
            prompt, policy, DlpScanPoint.user_prompt, user_id=user_id
        )

    def scan_tool_args(
        self,
        args: Mapping[str, Any] | str,
        policy: DlpPolicy,
        *,
        user_id: str | None = None,
    ) -> DlpScanResult:
        """Scan serialized tool call arguments."""
        text = (
            args
            if isinstance(args, str)
            else json.dumps(args, sort_keys=True, default=str)
        )
        return self._engine.scan(text, policy, DlpScanPoint.tool_args, user_id=user_id)

    def scan_tool_result(
        self, result_text: str, policy: DlpPolicy, *, user_id: str | None = None
    ) -> DlpScanResult:
        """Scan tool execution output."""
        return self._engine.scan(
            result_text, policy, DlpScanPoint.tool_result, user_id=user_id
        )

    def scan_file_upload(
        self, content: str, policy: DlpPolicy, *, user_id: str | None = None
    ) -> DlpScanResult:
        """Scan uploaded file text content."""
        return self._engine.scan(
            content, policy, DlpScanPoint.file_upload, user_id=user_id
        )

    def scan_output_export(
        self, content: str, policy: DlpPolicy, *, user_id: str | None = None
    ) -> DlpScanResult:
        """Scan exported output payload."""
        return self._engine.scan(
            content, policy, DlpScanPoint.output_export, user_id=user_id
        )

    def scan_memory_write(
        self, content: str, policy: DlpPolicy, *, user_id: str | None = None
    ) -> DlpScanResult:
        """Scan content before persisting to long-term memory."""
        return self._engine.scan(
            content, policy, DlpScanPoint.memory_write, user_id=user_id
        )


__all__ = ["DlpScanPointRouter"]
