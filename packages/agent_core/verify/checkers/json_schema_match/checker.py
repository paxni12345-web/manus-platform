"""Checker json_schema_match: validate JSON payload or file against a schema.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, offline-safe, read-only; zero runtime/app imports.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from packages.agent_core.verify.checker_registry import CheckerMeta
from packages.contracts.verify import (
    CheckerRisk,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
)


def _resolve_path(raw: str, workspace_root: Path | None) -> Path:
    candidate = Path(raw)
    if candidate.is_absolute() or workspace_root is None:
        return candidate
    return workspace_root / candidate


def _matches_json_type(value: object, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, int | float) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "null":
        return value is None
    return True


def _validate_schema(
    value: object,
    schema: dict[str, object],
    path: str = "$",
) -> tuple[str, str] | None:
    expected_type = schema.get("type")
    if isinstance(expected_type, str) and not _matches_json_type(value, expected_type):
        return (
            path,
            f"Expected type '{expected_type}' at {path}, got {type(value).__name__}.",
        )

    enum_vals = schema.get("enum")
    if isinstance(enum_vals, list) and value not in enum_vals:
        return path, f"Value {value!r} at {path} is not in enum {enum_vals!r}."

    if isinstance(value, str):
        min_len = schema.get("minLength")
        max_len = schema.get("maxLength")
        if isinstance(min_len, int) and len(value) < min_len:
            return path, f"String at {path} length {len(value)} < minLength {min_len}."
        if isinstance(max_len, int) and len(value) > max_len:
            return path, f"String at {path} length {len(value)} > maxLength {max_len}."

    if isinstance(value, int | float) and not isinstance(value, bool):
        minimum = schema.get("minimum")
        maximum = schema.get("maximum")
        if isinstance(minimum, int | float) and value < minimum:
            return path, f"Number {value} at {path} < minimum {minimum}."
        if isinstance(maximum, int | float) and value > maximum:
            return path, f"Number {value} at {path} > maximum {maximum}."

    if isinstance(value, dict):
        req = schema.get("required")
        if isinstance(req, list):
            for key in req:
                if isinstance(key, str) and key not in value:
                    return (
                        f"{path}.{key}",
                        f"Missing required property '{key}' at {path}.",
                    )
        props = schema.get("properties")
        if isinstance(props, dict):
            for key, sub_schema in props.items():
                if key in value and isinstance(sub_schema, dict):
                    err = _validate_schema(value[key], sub_schema, f"{path}.{key}")
                    if err is not None:
                        return err
            if schema.get("additionalProperties") is False:
                extra = [k for k in value if k not in props]
                if extra:
                    return (
                        f"{path}.{extra[0]}",
                        f"Unexpected additional property '{extra[0]}' at {path}.",
                    )

    if isinstance(value, list):
        min_items = schema.get("minItems")
        max_items = schema.get("maxItems")
        if isinstance(min_items, int) and len(value) < min_items:
            return (
                path,
                f"Array at {path} has {len(value)} item(s) < minItems {min_items}.",
            )
        if isinstance(max_items, int) and len(value) > max_items:
            return (
                path,
                f"Array at {path} has {len(value)} item(s) > maxItems {max_items}.",
            )
        items_schema = schema.get("items")
        if isinstance(items_schema, dict):
            for idx, item in enumerate(value):
                err = _validate_schema(item, items_schema, f"{path}[{idx}]")
                if err is not None:
                    return err

    return None


class JsonSchemaMatchChecker:
    """Validate JSON file or inline JSON payload against a JSON schema definition."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="json_schema_match",
            risk=CheckerRisk.low,
            est_cost_usd=Decimal("0"),
            timeout_s=5.0,
            description="Validate JSON file or snippet against a JSON schema.",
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
        """Parse JSON input and validate against criterion.params['schema']."""
        payload: object = None
        source_loc = "$"
        found_source = False

        if "data" in criterion.params:
            payload = criterion.params["data"]
            found_source = True
        else:
            raw_path = criterion.params.get("path")
            if not isinstance(raw_path, str) or not raw_path.strip():
                for ev in evidence:
                    if ev.path.strip().lower().endswith(".json"):
                        raw_path = ev.path.strip()
                        break
            if isinstance(raw_path, str) and raw_path.strip():
                source_loc = raw_path.strip()
                resolved = _resolve_path(source_loc, workspace_root)
                if not resolved.is_file():
                    return CheckResult(
                        criterion_id=criterion.id,
                        checker=self._meta.id,
                        outcome=CheckOutcome.fail,
                        reason=f"JSON file not found: {source_loc}",
                        location=source_loc,
                        confidence=1.0,
                    )
                try:
                    payload = json.loads(resolved.read_text(encoding="utf-8"))
                    found_source = True
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    return CheckResult(
                        criterion_id=criterion.id,
                        checker=self._meta.id,
                        outcome=CheckOutcome.fail,
                        reason=f"Invalid JSON in '{source_loc}': {exc}",
                        location=source_loc,
                        confidence=1.0,
                    )
            else:
                for ev in evidence:
                    if ev.snippet.strip():
                        try:
                            payload = json.loads(ev.snippet)
                            found_source = True
                            break
                        except json.JSONDecodeError:
                            continue

        if not found_source:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No JSON file or payload provided in params or evidence.",
                confidence=0.0,
            )

        schema = criterion.params.get("schema")
        if isinstance(schema, dict):
            err = _validate_schema(payload, schema)
            if err is not None:
                err_loc, err_msg = err
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=err_msg,
                    location=err_loc,
                    confidence=1.0,
                )

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=f"JSON valid against schema ({source_loc}).",
            evidence_refs=[
                EvidenceRef(kind="json", path=source_loc if source_loc != "$" else "")
            ],
            confidence=1.0,
        )


__all__ = ["JsonSchemaMatchChecker"]
