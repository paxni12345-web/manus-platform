"""Visual frame comparison to verify whether an action changed the screen."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ScreenDiffResult(BaseModel):
    """Summary of visual change between pre-action and post-action frames."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    changed: bool
    change_ratio: float = Field(ge=0.0, le=1.0)
    action_effective: bool


def compute_screen_diff(
    before: bytes,
    after: bytes,
    threshold: float = 0.005,
) -> ScreenDiffResult:
    """Compare two screenshot payloads and flag when the screen did not change."""
    if before == after:
        return ScreenDiffResult(changed=False, change_ratio=0.0, action_effective=False)
    max_len = max(len(before), len(after), 1)
    min_len = min(len(before), len(after))
    diff_bytes = sum(1 for i in range(min_len) if before[i] != after[i])
    diff_bytes += abs(len(before) - len(after))
    ratio = min(1.0, diff_bytes / max_len)
    changed = ratio >= threshold
    return ScreenDiffResult(
        changed=changed,
        change_ratio=ratio,
        action_effective=changed,
    )


__all__ = ["ScreenDiffResult", "compute_screen_diff"]
