"""Verify extracted claims against cited source content.

Callers: Verification pipeline, deterministic checkers.
Constraints: Local SourceReaderPort Protocol; zero agent_core runtime or DB imports.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict

from packages.agent_core.verify.claims_extractor import (
    ClaimKind,
    ExtractedClaim,
    normalize_thai_digits,
)
from packages.contracts.verify import CheckOutcome, CheckResult, EvidenceRef


@runtime_checkable
class SourceReaderPort(Protocol):
    """Dependency-inversion port for reading cited source content."""

    def read_source(self, ref: str) -> str | None:
        """Return source content for ref, or None if the source does not exist."""


class ClaimVerification(BaseModel):
    """Verification outcome for a single extracted claim."""

    model_config = ConfigDict(frozen=True)

    claim_id: str
    outcome: CheckOutcome
    reason: str
    source_ref: str | None = None


def _normalize_for_match(text: str) -> str:
    return " ".join(normalize_thai_digits(text).lower().split())


def _value_in_source(claim: ExtractedClaim, source_text: str) -> bool:
    norm_source = _normalize_for_match(source_text)
    norm_source_no_commas = norm_source.replace(",", "")
    candidates = [
        _normalize_for_match(claim.normalized_value),
        _normalize_for_match(claim.raw_text),
    ]
    return any(
        cand in norm_source or cand in norm_source_no_commas
        for cand in candidates
        if cand
    )


def verify_claims_detailed(
    claims: Sequence[ExtractedClaim],
    source_reader: SourceReaderPort,
    *,
    criterion_id: str = "claims_grounding",
) -> tuple[list[ClaimVerification], CheckResult]:
    """Verify claims against source_reader, catching hallucinated citations."""
    if not claims:
        return [], CheckResult(
            criterion_id=criterion_id,
            checker="claim_verifier",
            outcome=CheckOutcome.pass_,
            reason="No verifiable claims to check.",
            confidence=1.0,
        )

    verifications: list[ClaimVerification] = []
    evidence_refs: list[EvidenceRef] = []
    seen_refs: set[str] = set()
    source_cache: dict[str, str | None] = {}

    def get_source(ref: str) -> str | None:
        if ref not in source_cache:
            source_cache[ref] = source_reader.read_source(ref)
        return source_cache[ref]

    for claim in claims:
        ref = claim.source_ref
        if ref is None:
            verifications.append(
                ClaimVerification(
                    claim_id=claim.id,
                    outcome=CheckOutcome.uncertain,
                    reason=f"Claim '{claim.raw_text}' has no source_ref.",
                )
            )
            continue

        content = get_source(ref)
        if content is None:
            verifications.append(
                ClaimVerification(
                    claim_id=claim.id,
                    outcome=CheckOutcome.fail,
                    reason=f"Hallucinated or missing source citation: {ref}",
                    source_ref=ref,
                )
            )
            continue

        if ref not in seen_refs:
            seen_refs.add(ref)
            evidence_refs.append(
                EvidenceRef(
                    kind="source_citation",
                    path=ref if not ref.startswith("http") else "",
                    source_url=ref if ref.startswith("http") else None,
                    snippet=content[:300],
                    byte_size=len(content.encode("utf-8")),
                )
            )

        if claim.kind == ClaimKind.citation:
            if not content.strip():
                verifications.append(
                    ClaimVerification(
                        claim_id=claim.id,
                        outcome=CheckOutcome.fail,
                        reason=f"Cited source '{ref}' is empty.",
                        source_ref=ref,
                    )
                )
            else:
                verifications.append(
                    ClaimVerification(
                        claim_id=claim.id,
                        outcome=CheckOutcome.pass_,
                        reason=f"Citation '{ref}' resolved.",
                        source_ref=ref,
                    )
                )
        elif _value_in_source(claim, content):
            verifications.append(
                ClaimVerification(
                    claim_id=claim.id,
                    outcome=CheckOutcome.pass_,
                    reason=f"Claim '{claim.raw_text}' grounded in '{ref}'.",
                    source_ref=ref,
                )
            )
        else:
            verifications.append(
                ClaimVerification(
                    claim_id=claim.id,
                    outcome=CheckOutcome.fail,
                    reason=(
                        f"Claim '{claim.raw_text}' not found in cited source '{ref}'."
                    ),
                    source_ref=ref,
                )
            )

    failed = [v for v in verifications if v.outcome == CheckOutcome.fail]
    uncertain = [v for v in verifications if v.outcome == CheckOutcome.uncertain]
    passed = [v for v in verifications if v.outcome == CheckOutcome.pass_]

    if failed:
        overall = CheckOutcome.fail
        reason = f"{len(failed)} claim(s) failed verification: {failed[0].reason}"
        confidence = 0.95
    elif uncertain:
        overall = CheckOutcome.uncertain
        reason = (
            f"{len(passed)} claim(s) verified, {len(uncertain)} ungrounded "
            f"(no source_ref)."
        )
        confidence = 0.5
    else:
        overall = CheckOutcome.pass_
        reason = f"All {len(passed)} claim(s) verified against cited sources."
        confidence = 1.0

    result = CheckResult(
        criterion_id=criterion_id,
        checker="claim_verifier",
        outcome=overall,
        reason=reason,
        evidence_refs=evidence_refs,
        confidence=confidence,
    )
    return verifications, result


def verify_claims(
    claims: Sequence[ExtractedClaim],
    source_reader: SourceReaderPort,
    *,
    criterion_id: str = "claims_grounding",
) -> CheckResult:
    """Verify claims against cited sources and return aggregated CheckResult."""
    _, result = verify_claims_detailed(claims, source_reader, criterion_id=criterion_id)
    return result


__all__ = [
    "ClaimVerification",
    "SourceReaderPort",
    "verify_claims",
    "verify_claims_detailed",
]
