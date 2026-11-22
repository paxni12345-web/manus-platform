"""Unit tests for claim_verifier."""

from __future__ import annotations

from packages.agent_core.verify.claim_verifier import (
    verify_claims,
    verify_claims_detailed,
)
from packages.agent_core.verify.claims_extractor import ClaimKind, ExtractedClaim
from packages.contracts.verify import CheckOutcome


class _FakeSourceReader:
    def __init__(self, sources: dict[str, str]) -> None:
        self._sources = sources

    def read_source(self, ref: str) -> str | None:
        return self._sources.get(ref)


def test_verify_claims_catches_hallucinated_citation() -> None:
    reader = _FakeSourceReader({"doc.md": "Revenue was 500 THB."})
    claims = [
        ExtractedClaim(
            id="c1",
            kind=ClaimKind.citation,
            raw_text="[fake](https://hallucinated.example/404)",
            normalized_value="https://hallucinated.example/404",
            start_char=0,
            end_char=10,
            source_ref="https://hallucinated.example/404",
        )
    ]
    verifications, result = verify_claims_detailed(claims, reader)
    assert result.outcome == CheckOutcome.fail
    assert "Hallucinated or missing" in result.reason
    assert verifications[0].outcome == CheckOutcome.fail


def test_verify_claims_passes_grounded_thai_digits() -> None:
    reader = _FakeSourceReader({"report.txt": "ยอดขายรวม 12500 บาท ในปี 2567"})
    claims = [
        ExtractedClaim(
            id="c1",
            kind=ClaimKind.number,
            raw_text="๑๒,๕๐๐",
            normalized_value="12500",
            start_char=0,
            end_char=6,
            source_ref="report.txt",
        ),
        ExtractedClaim(
            id="c2",
            kind=ClaimKind.citation,
            raw_text="[source:report.txt]",
            normalized_value="report.txt",
            start_char=7,
            end_char=26,
            source_ref="report.txt",
        ),
    ]
    result = verify_claims(claims, reader)
    assert result.outcome == CheckOutcome.pass_
    assert len(result.evidence_refs) == 1


def test_verify_claims_mismatch_in_existing_source() -> None:
    reader = _FakeSourceReader({"report.txt": "Revenue was 100 USD."})
    claims = [
        ExtractedClaim(
            id="c1",
            kind=ClaimKind.number,
            raw_text="999",
            normalized_value="999",
            start_char=0,
            end_char=3,
            source_ref="report.txt",
        )
    ]
    result = verify_claims(claims, reader)
    assert result.outcome == CheckOutcome.fail
    assert "not found" in result.reason


def test_verify_claims_ungrounded_returns_uncertain() -> None:
    reader = _FakeSourceReader({})
    claims = [
        ExtractedClaim(
            id="c1",
            kind=ClaimKind.number,
            raw_text="42",
            normalized_value="42",
            start_char=0,
            end_char=2,
            source_ref=None,
        )
    ]
    result = verify_claims(claims, reader)
    assert result.outcome == CheckOutcome.uncertain
