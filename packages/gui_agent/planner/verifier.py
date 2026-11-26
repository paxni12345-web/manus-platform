"""Action outcome verifier combining screen diff, OCR, and a11y signals."""

from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from packages.contracts.gui import GuiActionOutcome


class VerifyStatus(StrEnum):
    """Tri-state verification outcome for a GUI action."""

    succeeded = "succeeded"
    failed = "failed"
    uncertain = "uncertain"


class VerifyExpectation(BaseModel):
    """Expected post-action screen signals."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    expect_screen_change: bool = True
    expected_ocr_substrings: tuple[str, ...] = ()
    expected_a11y_names: tuple[str, ...] = ()
    forbidden_ocr_substrings: tuple[str, ...] = ()


class VerifyResult(BaseModel):
    """Structured verification result."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    status: VerifyStatus
    reason: str
    screen_changed: bool
    matched_evidence: tuple[str, ...] = ()


class ActionVerifier:
    """Verifies whether a GUI action achieved its expected screen transition."""

    def verify(
        self,
        *,
        before_hash: str,
        after_hash: str,
        outcome: GuiActionOutcome,
        after_ocr: str = "",
        after_a11y_names: Sequence[str] = (),
        expectation: VerifyExpectation | None = None,
    ) -> VerifyResult:
        """Evaluate post-action state as succeeded, failed, or uncertain."""
        screen_changed = before_hash != after_hash
        if not outcome.ok:
            return VerifyResult(
                status=VerifyStatus.failed,
                reason=outcome.error or "Action execution returned ok=False",
                screen_changed=screen_changed,
            )

        exp = expectation or VerifyExpectation()
        ocr_lower = after_ocr.lower()
        a11y_lower = {name.lower() for name in after_a11y_names}

        for forbidden in exp.forbidden_ocr_substrings:
            if forbidden.lower() in ocr_lower:
                return VerifyResult(
                    status=VerifyStatus.failed,
                    reason=f"Forbidden text appeared: '{forbidden}'",
                    screen_changed=screen_changed,
                )

        matched: list[str] = []
        missing: list[str] = []
        for sub in exp.expected_ocr_substrings:
            if sub.lower() in ocr_lower:
                matched.append(f"ocr:{sub}")
            else:
                missing.append(f"ocr:{sub}")
        for name in exp.expected_a11y_names:
            if name.lower() in a11y_lower:
                matched.append(f"a11y:{name}")
            else:
                missing.append(f"a11y:{name}")

        if missing:
            return VerifyResult(
                status=VerifyStatus.failed
                if not screen_changed
                else VerifyStatus.uncertain,
                reason=f"Missing expected evidence: {', '.join(missing)}",
                screen_changed=screen_changed,
                matched_evidence=tuple(matched),
            )

        if exp.expect_screen_change and not screen_changed and not matched:
            return VerifyResult(
                status=VerifyStatus.uncertain,
                reason="Screen hash unchanged and no explicit evidence matched",
                screen_changed=False,
            )

        return VerifyResult(
            status=VerifyStatus.succeeded,
            reason="Post-action state verified",
            screen_changed=screen_changed,
            matched_evidence=tuple(matched),
        )
