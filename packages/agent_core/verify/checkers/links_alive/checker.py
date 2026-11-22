"""Checker links_alive: verify external URLs using syntax checks and probe results.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, 100% offline-safe; zero runtime/app imports.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse

from packages.agent_core.verify.checker_registry import CheckerMeta
from packages.contracts.verify import (
    CheckerRisk,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
)

_URL_RE = re.compile(r"https?://[^\s<>'\"\)\]]+")
_PROBE_KINDS = frozenset({"http_probe", "link_check", "url_status"})


def _collect_urls(
    criterion: CriteriaItem, evidence: Sequence[EvidenceRef]
) -> list[str]:
    urls: list[str] = []
    raw_urls = criterion.params.get("urls")
    if isinstance(raw_urls, list):
        urls.extend(str(u).strip() for u in raw_urls if str(u).strip())
    raw_text = criterion.params.get("text")
    if isinstance(raw_text, str):
        urls.extend(_URL_RE.findall(raw_text))
    for ev in evidence:
        if ev.source_url and ev.source_url.strip():
            urls.append(ev.source_url.strip())
        if ev.kind not in _PROBE_KINDS and ev.snippet:
            urls.extend(_URL_RE.findall(ev.snippet))
    return list(dict.fromkeys(urls))


class LinksAliveChecker:
    """Verify external URLs against recorded HTTP probe results (offline-safe)."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="links_alive",
            risk=CheckerRisk.medium,
            est_cost_usd=Decimal("0"),
            timeout_s=10.0,
            description=(
                "Verify external URLs are well-formed and alive via recorded "
                "probe evidence."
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
        """Validate URL syntax and check recorded HTTP probe statuses."""
        del workspace_root
        urls = _collect_urls(criterion, evidence)
        if not urls:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No external URLs found in criterion params or evidence.",
                confidence=0.0,
            )

        for url in urls:
            parsed = urlparse(url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=f"Malformed URL: {url}",
                    location=url,
                    confidence=1.0,
                )

        probes: dict[str, int] = {}
        raw_probes = criterion.params.get("probe_results")
        if isinstance(raw_probes, dict):
            for k, v in raw_probes.items():
                if isinstance(v, int):
                    probes[str(k).strip()] = v

        for ev in evidence:
            if ev.kind in _PROBE_KINDS and ev.source_url:
                m = re.search(r"\b(\d{3})\b", ev.snippet)
                if m:
                    probes[ev.source_url.strip()] = int(m.group(1))

        missing_probes: list[str] = []
        for url in urls:
            status = probes.get(url)
            if status is None:
                missing_probes.append(url)
            elif status >= 400 or status < 200:
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=f"External link '{url}' returned HTTP {status}.",
                    location=url,
                    confidence=1.0,
                )

        if missing_probes and not bool(
            criterion.params.get("allow_syntax_only", False)
        ):
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason=(
                    f"Offline check: no recorded HTTP probe result for "
                    f"{len(missing_probes)} "
                    f"URL(s) (first: {missing_probes[0]})."
                ),
                location=missing_probes[0],
                confidence=0.3,
            )

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=f"All {len(urls)} external link(s) verified.",
            confidence=1.0,
        )


__all__ = ["LinksAliveChecker"]
