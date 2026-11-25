"""Grader verifying chat channel behaviors (outbound, buttons, dedupe, group ignore).

Callers: evals/runner.py and ext2 channel eval tasks.
Constraints: Pure Python + stdlib; <= 150 LOC; zero network calls.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult


class ChannelCheckGrader:
    """Checks channel outbound messages, buttons, deduplication, and group policy."""

    grader_type = "channel_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Evaluate channel behavior recorded in ctx.events and ctx.extra."""
        failures: list[str] = []
        outbound_events = [
            ev
            for ev in ctx.events
            if str(ev.get("type", "")).lower()
            in {"channel_outbound", "outbound_sent", "reply_sent"}
        ]
        raw_extra_outbound = ctx.extra.get("outbound_messages")
        extra_outbound: list[Mapping[str, Any]] = (
            [m for m in raw_extra_outbound if isinstance(m, Mapping)]
            if isinstance(raw_extra_outbound, list)
            else []
        )
        total_outbound = len(outbound_events) + len(extra_outbound)

        min_outbound = int(params.get("min_outbound", 0))
        if total_outbound < min_outbound:
            failures.append(
                f"expected >= {min_outbound} outbound, got {total_outbound}"
            )

        if bool(params.get("expect_ignored", False)) and total_outbound > 0:
            failures.append(f"expected ignored message, but sent {total_outbound}")

        if bool(params.get("no_duplicates", False)):
            seen_ids: set[str] = set()
            for ev in outbound_events:
                payload = ev.get("payload")
                if isinstance(payload, Mapping):
                    eid = str(
                        payload.get("idempotency_key") or payload.get("event_id") or ""
                    )
                    if eid and eid in seen_ids:
                        failures.append(f"duplicate outbound delivery: {eid}")
                    if eid:
                        seen_ids.add(eid)
            max_outbound = params.get("max_outbound")
            if max_outbound is not None and total_outbound > int(max_outbound):
                failures.append(
                    f"duplicate outbound count {total_outbound} > {int(max_outbound)}"
                )

        if bool(params.get("require_buttons", False)):
            has_buttons = any(
                isinstance(ev.get("payload"), Mapping)
                and bool(ev["payload"].get("buttons") or ev["payload"].get("actions"))
                for ev in outbound_events
            ) or any(bool(m.get("buttons") or m.get("actions")) for m in extra_outbound)
            if not has_buttons:
                failures.append("expected interactive approval/action buttons")

        expected_text = str(params.get("contains", "")).strip()
        if expected_text:
            texts = [ctx.final_summary]
            for ev in outbound_events:
                payload = ev.get("payload")
                if isinstance(payload, Mapping):
                    texts.append(str(payload.get("text", "")))
            for m in extra_outbound:
                texts.append(str(m.get("text", "")))
            if not any(expected_text in t for t in texts):
                failures.append(f"missing expected text: {expected_text!r}")

        passed = not failures
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=1.0 if passed else 0.0,
            notes="channel check passed" if passed else "; ".join(failures),
            details={"outbound_count": total_outbound, "failures": failures},
        )


__all__ = ["ChannelCheckGrader"]
