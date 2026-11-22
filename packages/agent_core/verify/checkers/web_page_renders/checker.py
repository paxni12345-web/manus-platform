"""Checker web_page_renders: verify web page renders cleanly without console errors.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, offline-safe, read-only; zero runtime/app imports.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from bs4 import BeautifulSoup

from packages.agent_core.verify.checker_registry import CheckerMeta
from packages.contracts.verify import (
    CheckerRisk,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
)

_CONSOLE_KINDS = frozenset(
    {"browser_console", "render_log", "page_render", "console_error"}
)


def _resolve_path(raw: str, workspace_root: Path | None) -> Path:
    candidate = Path(raw)
    if candidate.is_absolute() or workspace_root is None:
        return candidate
    return workspace_root / candidate


class WebPageRendersChecker:
    """Verify web page HTML renders non-empty DOM and has zero console/HTTP errors."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="web_page_renders",
            risk=CheckerRisk.medium,
            est_cost_usd=Decimal("0"),
            timeout_s=10.0,
            description=(
                "Verify web page DOM renders non-empty content without console errors."
            ),
        )

    @property
    def meta(self) -> CheckerMeta:
        """Return immutable metadata for this checker."""
        return self._meta

    async def check(
        self,
        criterion: CriteriaItem,
        evidence: Sequence[EvidenceRef],
        workspace_root: Path | None = None,
    ) -> CheckResult:
        """Check recorded console/render logs and HTML DOM structure."""
        console_errors: list[str] = []
        raw_errors = criterion.params.get("console_errors")
        if isinstance(raw_errors, list):
            console_errors.extend(str(e) for e in raw_errors if str(e).strip())

        for ev in evidence:
            if ev.kind in _CONSOLE_KINDS and ev.snippet.strip():
                lowered = ev.snippet.lower()
                if (
                    ev.kind == "console_error"
                    or "uncaught" in lowered
                    or "referenceerror" in lowered
                    or "typeerror" in lowered
                    or "syntaxerror" in lowered
                    or "error:" in lowered
                ):
                    console_errors.append(ev.snippet.strip())

        if console_errors:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Console error(s) detected: {console_errors[0][:200]}",
                location="console:1",
                confidence=1.0,
            )

        http_status = criterion.params.get("http_status")
        if isinstance(http_status, int) and http_status >= 400:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Web page returned HTTP error status {http_status}.",
                location=f"http:{http_status}",
                confidence=1.0,
            )

        html_text: str | None = None
        source_name = "html"
        raw_path = criterion.params.get("path")
        if not isinstance(raw_path, str) or not raw_path.strip():
            for ev in evidence:
                if ev.path.strip().lower().endswith((".html", ".htm")):
                    raw_path = ev.path.strip()
                    break

        if isinstance(raw_path, str) and raw_path.strip():
            source_name = raw_path.strip()
            resolved = _resolve_path(source_name, workspace_root)
            if not resolved.is_file():
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=f"HTML file not found: {source_name}",
                    location=source_name,
                    confidence=1.0,
                )
            html_text = resolved.read_text(encoding="utf-8", errors="replace")
        elif isinstance(criterion.params.get("html"), str):
            html_text = str(criterion.params["html"])
        else:
            for ev in evidence:
                if ev.kind in {"html", "dom_snapshot"} and ev.snippet.strip():
                    html_text = ev.snippet
                    break

        if html_text is None:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No HTML file, DOM snapshot, or render evidence provided.",
                confidence=0.0,
            )

        soup = BeautifulSoup(html_text, "html.parser")
        body = soup.body or soup
        visible_text = body.get_text(" ", strip=True)
        if not visible_text:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Rendered page '{source_name}' has empty visible content.",
                location=f"{source_name}:body",
                confidence=1.0,
            )

        req_selectors = criterion.params.get("required_selectors")
        if isinstance(req_selectors, list):
            for sel in req_selectors:
                if isinstance(sel, str) and not soup.select(sel):
                    return CheckResult(
                        criterion_id=criterion.id,
                        checker=self._meta.id,
                        outcome=CheckOutcome.fail,
                        reason=f"Required selector '{sel}' missing from rendered DOM.",
                        location=f"{source_name}:{sel}",
                        confidence=1.0,
                    )

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=f"Web page '{source_name}' rendered cleanly with 0 console errors.",
            evidence_refs=[EvidenceRef(kind="html", path=source_name)],
            confidence=1.0,
        )


__all__ = ["WebPageRendersChecker"]
