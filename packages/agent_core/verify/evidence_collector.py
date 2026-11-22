"""Size-bounded, secret-scrubbed evidence collector and sufficiency evaluator.

Callers: Blind verifier, repair loop, unit tests.
Constraints: Files validated via path_guard; secrets scrubbed; missing -> uncertain.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from pathlib import Path
from typing import Final

from packages.contracts.verify import (
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
)
from packages.security.path_guard import resolve_in_workspace
from packages.security.secret_scrubber import SecretScrubber

DEFAULT_MAX_SNIPPET_CHARS: Final[int] = 4000
DEFAULT_MAX_FILE_BYTES: Final[int] = 16384


def _bound_text(text: str, max_chars: int) -> tuple[str, bool]:
    """Truncate text to max_chars and report whether truncation occurred."""
    if max_chars <= 0:
        return "", bool(text)
    if len(text) <= max_chars:
        return text, False
    return text[:max_chars], True


def _sha256_bytes(data: bytes) -> str:
    """Return hex SHA-256 digest of bytes."""
    return hashlib.sha256(data).hexdigest()


class EvidenceCollector:
    """Collects scrubbed, size-bounded EvidenceRefs and checks evidence sufficiency."""

    def __init__(
        self,
        *,
        scrubber: SecretScrubber | None = None,
        max_snippet_chars: int = DEFAULT_MAX_SNIPPET_CHARS,
        max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    ) -> None:
        self._scrubber = scrubber or SecretScrubber()
        self._max_snippet_chars = max_snippet_chars
        self._max_file_bytes = max_file_bytes

    def collect_file(
        self,
        path: str,
        workspace_root: str | Path,
        *,
        max_bytes: int | None = None,
        max_chars: int | None = None,
    ) -> EvidenceRef:
        """Read workspace file via path_guard, scrub secrets, and bound size."""
        resolved = resolve_in_workspace(path, workspace_root)
        raw_bytes = resolved.read_bytes()
        byte_limit = max_bytes if max_bytes is not None else self._max_file_bytes
        char_limit = max_chars if max_chars is not None else self._max_snippet_chars

        bounded_bytes = raw_bytes[:byte_limit]
        text = bounded_bytes.decode("utf-8", errors="replace")
        scrubbed = self._scrubber.scrub_text(text)
        snippet, char_truncated = _bound_text(scrubbed, char_limit)

        return EvidenceRef(
            kind="file",
            path=path,
            sha256=_sha256_bytes(raw_bytes),
            snippet=snippet,
            byte_size=len(raw_bytes),
            truncated=len(raw_bytes) > byte_limit or char_truncated,
        )

    def collect_tool_output(
        self,
        tool_name: str,
        output: str,
        *,
        max_chars: int | None = None,
    ) -> EvidenceRef:
        """Scrub and size-bound a tool output string into an EvidenceRef."""
        char_limit = max_chars if max_chars is not None else self._max_snippet_chars
        scrubbed = self._scrubber.scrub_text(output)
        snippet, truncated = _bound_text(scrubbed, char_limit)
        raw_bytes = scrubbed.encode("utf-8")
        return EvidenceRef(
            kind="tool_output",
            path=tool_name,
            sha256=_sha256_bytes(raw_bytes),
            snippet=snippet,
            byte_size=len(raw_bytes),
            truncated=truncated,
        )

    def collect_citation(
        self,
        source_url: str,
        snippet: str,
        *,
        max_chars: int | None = None,
    ) -> EvidenceRef:
        """Scrub and size-bound a citation snippet into an EvidenceRef."""
        char_limit = max_chars if max_chars is not None else self._max_snippet_chars
        scrubbed = self._scrubber.scrub_text(snippet)
        bounded, truncated = _bound_text(scrubbed, char_limit)
        raw_bytes = scrubbed.encode("utf-8")
        return EvidenceRef(
            kind="citation",
            source_url=source_url,
            sha256=_sha256_bytes(raw_bytes),
            snippet=bounded,
            byte_size=len(raw_bytes),
            truncated=truncated,
        )

    @staticmethod
    def evaluate_sufficiency(
        criterion: CriteriaItem,
        evidence_refs: Sequence[EvidenceRef],
    ) -> CheckResult | None:
        """Return CheckOutcome.uncertain if evidence is missing; None if sufficient."""
        if not evidence_refs:
            return CheckResult(
                criterion_id=criterion.id,
                checker=criterion.checker,
                outcome=CheckOutcome.uncertain,
                reason="Missing evidence: no evidence references provided",
                confidence=0.0,
            )

        required_path = criterion.params.get("path")
        if isinstance(required_path, str) and required_path:
            if not any(ref.path == required_path for ref in evidence_refs):
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=criterion.checker,
                    outcome=CheckOutcome.uncertain,
                    reason=(f"Missing evidence for required path {required_path!r}"),
                    confidence=0.0,
                )

        required_kind = criterion.params.get("evidence_kind")
        if isinstance(required_kind, str) and required_kind:
            if not any(ref.kind == required_kind for ref in evidence_refs):
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=criterion.checker,
                    outcome=CheckOutcome.uncertain,
                    reason=(f"Missing evidence of required kind {required_kind!r}"),
                    confidence=0.0,
                )

        return None


__all__ = [
    "DEFAULT_MAX_FILE_BYTES",
    "DEFAULT_MAX_SNIPPET_CHARS",
    "EvidenceCollector",
]
