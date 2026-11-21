"""Grader validating JSON output against a lightweight JSON Schema subset.

Callers: evals/runner.py and unit tests.
Constraints: Pure Python + stdlib; <200 LOC; zero network calls.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult, extract_target_text

_TYPE_MAP: dict[str, tuple[type[Any], ...]] = {
    "object": (dict,),
    "array": (list,),
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
    "null": (type(None),),
}


def _check_type(val: Any, expected: str) -> bool:
    if expected == "integer":
        return isinstance(val, int) and not isinstance(val, bool)
    if expected == "number":
        return isinstance(val, (int, float)) and not isinstance(val, bool)
    types = _TYPE_MAP.get(expected)
    return isinstance(val, types) if types else True


def _validate(val: Any, schema: Mapping[str, Any], path: str, errs: list[str]) -> None:
    expected_type = schema.get("type")
    if isinstance(expected_type, str) and not _check_type(val, expected_type):
        errs.append(f"{path}: expected {expected_type}, got {type(val).__name__}")
        return
    if isinstance(expected_type, list) and not any(
        _check_type(val, str(t)) for t in expected_type
    ):
        errs.append(f"{path}: expected one of {expected_type}")
        return

    if "enum" in schema and val not in schema["enum"]:
        errs.append(f"{path}: value {val!r} not in enum")

    if isinstance(val, str):
        if "minLength" in schema and len(val) < int(schema["minLength"]):
            errs.append(f"{path}: length {len(val)} < minLength {schema['minLength']}")
        if "maxLength" in schema and len(val) > int(schema["maxLength"]):
            errs.append(f"{path}: length {len(val)} > maxLength {schema['maxLength']}")
        if "pattern" in schema and not re.search(str(schema["pattern"]), val):
            errs.append(f"{path}: does not match pattern {schema['pattern']!r}")

    if isinstance(val, (int, float)) and not isinstance(val, bool):
        if "minimum" in schema and val < float(schema["minimum"]):
            errs.append(f"{path}: {val} < minimum {schema['minimum']}")
        if "maximum" in schema and val > float(schema["maximum"]):
            errs.append(f"{path}: {val} > maximum {schema['maximum']}")

    if isinstance(val, dict):
        for req in schema.get("required") or ():
            if req not in val:
                errs.append(f"{path}: missing required key {req!r}")
        props = schema.get("properties") or {}
        if isinstance(props, Mapping):
            for k, sub in props.items():
                if k in val and isinstance(sub, Mapping):
                    _validate(val[k], sub, f"{path}.{k}", errs)
        if schema.get("additionalProperties") is False and isinstance(props, Mapping):
            extra = sorted(set(val) - set(props))
            if extra:
                errs.append(f"{path}: unexpected keys {extra}")

    if isinstance(val, list):
        if "minItems" in schema and len(val) < int(schema["minItems"]):
            errs.append(f"{path}: {len(val)} < minItems {schema['minItems']}")
        if "maxItems" in schema and len(val) > int(schema["maxItems"]):
            errs.append(f"{path}: {len(val)} > maxItems {schema['maxItems']}")
        item_schema = schema.get("items")
        if isinstance(item_schema, Mapping):
            for idx, item in enumerate(val):
                _validate(item, item_schema, f"{path}[{idx}]", errs)


class JsonSchemaCheckGrader:
    """Validates JSON file or summary text against a JSON Schema mapping."""

    grader_type = "json_schema_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Parse JSON target and validate against `params['schema']`."""
        text, err = extract_target_text(ctx, params)
        if err is not None:
            return GradeResult(
                grader_type=self.grader_type, passed=False, score=0.0, notes=err
            )
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes=f"Invalid JSON: {exc}",
            )
        schema = params.get("schema")
        if not isinstance(schema, Mapping):
            return GradeResult(
                grader_type=self.grader_type,
                passed=True,
                score=1.0,
                notes="Valid JSON (no schema provided)",
            )
        errors: list[str] = []
        _validate(payload, schema, "$", errors)
        passed = not errors
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=1.0 if passed else 0.0,
            notes="JSON schema valid" if passed else "; ".join(errors[:5]),
            details={"errors": errors},
        )
