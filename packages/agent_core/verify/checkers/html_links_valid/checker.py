"""Checker html_links_valid: verify internal HTML links, fragments, and asset paths.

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

_EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "tel:", "javascript:", "data:")


def _resolve_path(raw: str, workspace_root: Path | None) -> Path:
    candidate = Path(raw)
    if candidate.is_absolute() or workspace_root is None:
        return candidate
    return workspace_root / candidate


class HtmlLinksValidChecker:
    """Verify that internal links, fragments (#id), and local assets in HTML resolve."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="html_links_valid",
            risk=CheckerRisk.low,
            est_cost_usd=Decimal("0"),
            timeout_s=10.0,
            description=(
                "Verify internal HTML links, #fragments, and local asset "
                "references exist."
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
        """Parse HTML and verify all internal links and fragment targets."""
        html_text: str | None = None
        base_dir: Path | None = workspace_root
        source_name = "html_snippet"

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
            base_dir = resolved.parent
        elif isinstance(criterion.params.get("html"), str):
            html_text = str(criterion.params["html"])
        else:
            for ev in evidence:
                if ev.snippet.strip():
                    html_text = ev.snippet
                    break

        if html_text is None:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No HTML file or content provided in params or evidence.",
                confidence=0.0,
            )

        soup = BeautifulSoup(html_text, "html.parser")
        element_ids = {str(el["id"]) for el in soup.find_all(True) if el.get("id")}
        disallow_empty_hash = bool(criterion.params.get("disallow_empty_hash", True))

        checked = 0
        for tag_name, attr in (
            ("a", "href"),
            ("img", "src"),
            ("link", "href"),
            ("script", "src"),
        ):
            for tag in soup.find_all(tag_name):
                raw_val = tag.get(attr)
                if not isinstance(raw_val, str):
                    continue
                target = raw_val.strip()
                if not target or target.startswith(_EXTERNAL_PREFIXES):
                    continue
                checked += 1
                if target == "#":
                    if disallow_empty_hash:
                        return CheckResult(
                            criterion_id=criterion.id,
                            checker=self._meta.id,
                            outcome=CheckOutcome.fail,
                            reason=(
                                f"Empty fragment link '{attr}=\"#\"' in <{tag_name}>."
                            ),
                            location=f"{source_name}:{tag_name}[{attr}={target}]",
                            confidence=1.0,
                        )
                    continue
                if target.startswith("#"):
                    frag = target[1:]
                    if frag not in element_ids:
                        return CheckResult(
                            criterion_id=criterion.id,
                            checker=self._meta.id,
                            outcome=CheckOutcome.fail,
                            reason=(
                                f"Broken internal fragment '#{frag}' (target id "
                                f"missing)."
                            ),
                            location=f"{source_name}:{tag_name}[{attr}={target}]",
                            confidence=1.0,
                        )
                    continue

                rel_path = target.split("#", 1)[0].split("?", 1)[0]
                if not rel_path:
                    continue
                candidate = (
                    (base_dir / rel_path) if base_dir is not None else Path(rel_path)
                )
                if not candidate.exists():
                    return CheckResult(
                        criterion_id=criterion.id,
                        checker=self._meta.id,
                        outcome=CheckOutcome.fail,
                        reason=(
                            f"Broken local {tag_name} reference: '{rel_path}' not "
                            f"found."
                        ),
                        location=f"{source_name}:{tag_name}[{attr}={target}]",
                        confidence=1.0,
                    )

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=(
                f"All {checked} internal link(s)/asset(s) in {source_name} resolved."
            ),
            evidence_refs=[EvidenceRef(kind="html", path=source_name)],
            confidence=1.0,
        )


__all__ = ["HtmlLinksValidChecker"]
