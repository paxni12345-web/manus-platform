"""Safe non-eval event matching DSL for reactive triggers.

Callers: TriggerRegistry, TriggerIngestWorker, and unit tests.
Constraints: Pure declarative operator table; never calls eval/exec/getattr.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from packages.contracts.errors import AppError, ErrorCode

_ALLOWED_OPS: Final[frozenset[str]] = frozenset(
    {"eq", "ne", "contains", "in", "gt", "lt", "exists"}
)


def _lookup_path(payload: Mapping[str, Any], field_path: str) -> tuple[bool, Any]:
    if "__" in field_path or not field_path.strip():
        raise AppError(
            ErrorCode.VALIDATION_ERROR, f"Unsafe filter field path: {field_path!r}"
        )
    cur: Any = payload
    for part in field_path.split("."):
        if isinstance(cur, Mapping) and part in cur:
            cur = cur[part]
        else:
            return False, None
    return True, cur


def matches_filter(filter_spec: Mapping[str, Any], payload: Mapping[str, Any]) -> bool:
    """Evaluate a declarative trigger filter DSL against an event payload."""
    if not filter_spec:
        return True
    if "and" in filter_spec:
        clauses = filter_spec["and"]
        if not isinstance(clauses, list):
            raise AppError(ErrorCode.VALIDATION_ERROR, "'and' filter must be a list")
        return all(matches_filter(c, payload) for c in clauses)
    if "or" in filter_spec:
        clauses = filter_spec["or"]
        if not isinstance(clauses, list):
            raise AppError(ErrorCode.VALIDATION_ERROR, "'or' filter must be a list")
        return any(matches_filter(c, payload) for c in clauses)
    if "not" in filter_spec:
        inner = filter_spec["not"]
        if not isinstance(inner, Mapping):
            raise AppError(ErrorCode.VALIDATION_ERROR, "'not' filter must be a dict")
        return not matches_filter(inner, payload)

    if "field" in filter_spec and "op" in filter_spec:
        op = str(filter_spec["op"])
        if op not in _ALLOWED_OPS:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, f"Unsupported filter operator: {op!r}"
            )
        found, actual = _lookup_path(payload, str(filter_spec["field"]))
        expected = filter_spec.get("value")
        if op == "exists":
            return found if expected is not False else not found
        if not found:
            return False
        if op == "eq":
            return bool(actual == expected)
        if op == "ne":
            return bool(actual != expected)
        if op == "contains":
            return isinstance(actual, str | list) and expected in actual
        if op == "in":
            return isinstance(expected, list | tuple | set) and actual in expected
        if op == "gt":
            return (
                isinstance(actual, int | float)
                and isinstance(expected, int | float)
                and actual > expected
            )
        return (
            isinstance(actual, int | float)
            and isinstance(expected, int | float)
            and actual < expected
        )

    raise AppError(ErrorCode.VALIDATION_ERROR, "Malformed trigger filter expression")


__all__ = ["matches_filter"]
