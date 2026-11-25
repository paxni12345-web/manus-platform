"""Deterministic failure taxonomy classifier for execution traces.

Callers: reflection_store, learning_worker, post-mortem analytics.
Constraints: Supports all 10 FailureCategory values; deterministic; <= 300 LOC.
"""

from __future__ import annotations

from typing import Any, Final

from packages.contracts.learning import FailureCategory, FailureModeRecord

_CATEGORY_SPECS: Final[
    tuple[tuple[FailureCategory, str, tuple[str, ...], str], ...]
] = (
    (
        FailureCategory.loop_same_action,
        "FM_LOOP_SAME_ACTION",
        ("loop", "repeated action", "same action", "stuck repeating"),
        "Break out of repeated identical actions and inspect state before retrying.",
    ),
    (
        FailureCategory.element_not_found,
        "FM_ELEMENT_NOT_FOUND",
        ("element not found", "selector", "no such element", "locator"),
        "Re-query the DOM or wait for dynamic content before clicking a selector.",
    ),
    (
        FailureCategory.misinterpreted_goal,
        "FM_MISINTERPRETED_GOAL",
        ("misinterpreted", "wrong goal", "off-target", "objective mismatch"),
        "Restate acceptance criteria and verify constraints before executing steps.",
    ),
    (
        FailureCategory.wrong_tool_selected,
        "FM_WRONG_TOOL_SELECTED",
        ("wrong tool", "unsupported tool", "invalid tool"),
        "Check tool capabilities and select a tool matching the required operation.",
    ),
    (
        FailureCategory.insufficient_info,
        "FM_INSUFFICIENT_INFO",
        ("insufficient info", "missing context", "ambiguous", "not enough info"),
        "Gather missing inputs or ask a clarifying question before proceeding.",
    ),
    (
        FailureCategory.schema_validation,
        "FM_SCHEMA_VALIDATION",
        ("schema", "validation error", "pydantic", "json decode", "invalid payload"),
        "Validate structured arguments against the target schema before calling tools.",
    ),
    (
        FailureCategory.timeout_exceeded,
        "FM_TIMEOUT_EXCEEDED",
        ("timeout", "timed out", "deadline exceeded"),
        "Split long operations into smaller chunks or increase timeout within policy.",
    ),
    (
        FailureCategory.permission_denied,
        "FM_PERMISSION_DENIED",
        ("permission denied", "unauthorized", "forbidden", "403", "401"),
        "Verify user/org permissions and avoid restricted resources.",
    ),
    (
        FailureCategory.network_transient,
        "FM_NETWORK_TRANSIENT",
        ("network", "connection reset", "502", "503", "dns", "econnreset"),
        "Retry transient network failures with bounded exponential backoff.",
    ),
    (
        FailureCategory.budget_exhausted,
        "FM_BUDGET_EXHAUSTED",
        ("budget", "quota", "token limit", "cost limit", "max_steps"),
        "Conserve token and step budgets by summarizing intermediate outputs.",
    ),
)

_EXPLICIT_CATEGORY_MAP: Final[dict[str, tuple[FailureCategory, str, str]]] = {
    cat.value: (cat, code, hint) for cat, code, _kw, hint in _CATEGORY_SPECS
}


def _detect_repeated_action(trace: dict[str, Any]) -> bool:
    steps = trace.get("steps")
    if not isinstance(steps, list) or len(steps) < 3:
        return False
    actions = [(s.get("tool"), s.get("action")) for s in steps if isinstance(s, dict)]
    for idx in range(len(actions) - 2):
        if actions[idx] == actions[idx + 1] == actions[idx + 2]:
            return True
    return False


def classify_failure(trace: dict[str, Any]) -> FailureModeRecord:
    """Deterministically classify a failed execution trace into FailureModeRecord."""
    explicit = str(trace.get("failure_category", "")).strip().lower()
    if explicit in _EXPLICIT_CATEGORY_MAP:
        cat, code, hint = _EXPLICIT_CATEGORY_MAP[explicit]
        return FailureModeRecord(
            code=code,
            category=cat,
            confidence=0.98,
            lesson_hint=hint,
        )

    if _detect_repeated_action(trace):
        cat, code, hint = _EXPLICIT_CATEGORY_MAP[FailureCategory.loop_same_action.value]
        return FailureModeRecord(
            code=code,
            category=cat,
            confidence=0.92,
            lesson_hint=hint,
        )

    haystack = " ".join(
        [
            str(trace.get("error", "")),
            str(trace.get("reason", "")),
            str(trace.get("error_code", "")),
            str(trace.get("summary", "")),
        ]
    ).lower()

    for cat, code, keywords, hint in _CATEGORY_SPECS:
        if any(kw in haystack for kw in keywords):
            return FailureModeRecord(
                code=code,
                category=cat,
                confidence=0.85,
                lesson_hint=hint,
            )

    return FailureModeRecord(
        code="FM_INSUFFICIENT_INFO",
        category=FailureCategory.insufficient_info,
        confidence=0.5,
        lesson_hint="Collect more diagnostic context when failure cause is unclear.",
    )


__all__ = ["classify_failure"]
