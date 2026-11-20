"""JSON Schema generation and self-correcting Pydantic argument validation.

Callers: Concrete tool classes, ToolExecutor, and unit tests.
Constraints: Produces clear field-level error hints so the LLM can self-correct.
"""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any, Final

from pydantic import BaseModel, ValidationError

from packages.contracts.common import JsonDict
from packages.contracts.tool import RiskLevel, ToolSpec
from packages.tools.errors import ToolArgumentError

_JSON_TYPE_CHECKS: Final[dict[str, tuple[type[Any], ...]]] = {
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
    "array": (list, tuple),
    "object": (Mapping,),
}


def _lookup_local_ref(ref: str, defs: Mapping[str, Any]) -> dict[str, Any] | None:
    for prefix in ("#/$defs/", "#/definitions/"):
        if ref.startswith(prefix):
            target = defs.get(ref[len(prefix) :])
            if isinstance(target, Mapping):
                return deepcopy(dict(target))
    return None


def _inline_node(node: Any, defs: Mapping[str, Any], seen_refs: frozenset[str]) -> Any:
    if isinstance(node, list):
        return [_inline_node(item, defs, seen_refs) for item in node]
    if not isinstance(node, Mapping):
        return node
    ref = node.get("$ref")
    if isinstance(ref, str) and ref not in seen_refs:
        resolved = _lookup_local_ref(ref, defs)
        if resolved is not None:
            merged = {**resolved, **{k: v for k, v in node.items() if k != "$ref"}}
            return _inline_node(merged, defs, seen_refs | {ref})
    return {
        str(k): _inline_node(v, defs, seen_refs)
        for k, v in node.items()
        if k not in {"$defs", "definitions", "$schema"}
    }


def inline_json_schema_refs(schema: Mapping[str, Any]) -> JsonDict:
    """Resolve local #/$defs references inline so schemas are self-contained."""
    defs: dict[str, Any] = {}
    for def_key in ("$defs", "definitions"):
        raw_defs = schema.get(def_key)
        if isinstance(raw_defs, Mapping):
            defs.update({str(k): v for k, v in raw_defs.items()})
    resolved = _inline_node(dict(schema), defs, frozenset())
    if not isinstance(resolved, dict):
        return {"type": "object", "properties": {}}
    resolved.setdefault("type", "object")
    return resolved


def model_to_json_schema(
    args_model: type[BaseModel], *, inline_refs: bool = True
) -> JsonDict:
    """Generate a canonical JSON Schema object from a Pydantic BaseModel."""
    raw = args_model.model_json_schema()
    return inline_json_schema_refs(raw) if inline_refs else dict(raw)


def build_tool_spec(
    name: str,
    description: str,
    args_model: type[BaseModel],
    *,
    risk: RiskLevel = RiskLevel.low,
    timeout_s: int = 60,
    read_only: bool = False,
    inline_refs: bool = True,
) -> ToolSpec:
    """Construct a canonical ToolSpec from metadata and a Pydantic args model."""
    return ToolSpec(
        name=name,
        description=description,
        json_schema=model_to_json_schema(args_model, inline_refs=inline_refs),
        risk=risk,
        timeout_s=timeout_s,
        read_only=read_only,
    )


def _format_loc(loc: tuple[int | str, ...]) -> str:
    if not loc:
        return "<root>"
    parts: list[str] = []
    for item in loc:
        if isinstance(item, int):
            parts[-1] = f"{parts[-1]}[{item}]" if parts else f"[{item}]"
        else:
            parts.append(item)
    return ".".join(parts)


def _err_loc(err: Mapping[str, Any]) -> str:
    return _format_loc(tuple(err.get("loc", ())))


def build_validation_hint(
    exc: ValidationError, *, args_model: type[BaseModel] | None = None
) -> str:
    """Create a concise actionable hint telling the LLM how to fix errors."""
    hints: list[str] = []
    errors = exc.errors()
    if args_model is not None:
        fields = list(args_model.model_fields)
        required = [k for k, v in args_model.model_fields.items() if v.is_required()]
        if any(err.get("type") == "extra_forbidden" for err in errors):
            hints.append(f"Allowed parameters: {', '.join(fields) or '(none)'}.")
        if any(err.get("type") == "missing" for err in errors) and required:
            hints.append(f"Required parameters: {', '.join(required)}.")
    if not hints:
        bad = sorted({_err_loc(err) for err in errors})
        hints.append(f"Check field(s): {', '.join(bad)}.")
    return " ".join(hints)


def format_validation_error(
    exc: ValidationError,
    *,
    tool_name: str | None = None,
    args_model: type[BaseModel] | None = None,
) -> str:
    """Format Pydantic ValidationError into an LLM-readable field message."""
    label = f" for tool '{tool_name}'" if tool_name else ""
    lines = [
        f"- {_err_loc(e)} ({e.get('type', 'value_error')}): {e.get('msg', 'invalid')}"
        for e in exc.errors()
    ]
    hint = build_validation_hint(exc, args_model=args_model)
    body = "\n".join(lines) if lines else "- <root>: validation failed"
    return f"Invalid arguments{label}:\n{body}\nHint: {hint}"


def validate_args[ModelT: BaseModel](
    args_model: type[ModelT],
    raw_args: Mapping[str, Any] | ModelT,
    *,
    tool_name: str | None = None,
) -> ModelT:
    """Validate raw tool arguments against args_model or raise ToolArgumentError."""
    if isinstance(raw_args, args_model):
        return raw_args
    if not isinstance(raw_args, Mapping):
        label = f" for tool '{tool_name}'" if tool_name else ""
        msg = f"Expected JSON object arguments{label}, got {type(raw_args).__name__}."
        hint = f"Allowed fields: {', '.join(args_model.model_fields) or '(none)'}."
        raise ToolArgumentError(msg, hint=hint)
    try:
        return args_model.model_validate(dict(raw_args))
    except ValidationError as exc:
        errors = exc.errors()
        first = _err_loc(errors[0]) if errors else None
        structured = [
            {
                "field": _err_loc(e),
                "type": str(e.get("type", "value_error")),
                "message": str(e.get("msg", "invalid value")),
            }
            for e in errors
        ]
        msg = format_validation_error(exc, tool_name=tool_name, args_model=args_model)
        hint = build_validation_hint(exc, args_model=args_model)
        raise ToolArgumentError(
            msg,
            field=None if first == "<root>" else first,
            hint=hint,
            details={"errors": structured},
        ) from exc


def validate_raw_json_args(
    schema: Mapping[str, Any],
    raw_args: Mapping[str, Any],
    *,
    tool_name: str | None = None,
) -> JsonDict:
    """Lightweight JSON-Schema object check for tools without a Pydantic model."""
    tname = tool_name or "tool"
    if not isinstance(raw_args, Mapping):
        raise ToolArgumentError(
            f"Arguments for {tname} must be a JSON object.",
            hint="Provide key/value arguments as a JSON object.",
        )
    payload = dict(raw_args)
    props = schema.get("properties")
    prop_map = props if isinstance(props, Mapping) else {}
    req = schema.get("required")
    req_fields = [str(x) for x in req] if isinstance(req, list) else []
    for field in req_fields:
        if field not in payload:
            msg = f"Missing required field '{field}' for tool '{tname}'."
            hint = f"Required fields: {', '.join(req_fields)}."
            raise ToolArgumentError(msg, field=field, hint=hint)

    if schema.get("additionalProperties") is False:
        unknown = sorted(set(payload) - set(prop_map))
        if unknown:
            allowed = ", ".join(sorted(map(str, prop_map))) or "(none)"
            msg = f"Unknown field(s) {', '.join(unknown)} for tool '{tname}'."
            raise ToolArgumentError(
                msg, field=unknown[0], hint=f"Allowed fields: {allowed}."
            )

    for key, val in payload.items():
        if val is None or not isinstance(prop_map.get(key), Mapping):
            continue
        expected = prop_map[key].get("type")
        if isinstance(expected, str) and expected in _JSON_TYPE_CHECKS:
            types = _JSON_TYPE_CHECKS[expected]
            bad_num = expected in {"integer", "number"} and isinstance(val, bool)
            if bad_num or not isinstance(val, types):
                msg = f"Field '{key}' expected {expected}, got {type(val).__name__}."
                hint = f"Provide a valid {expected} value for '{key}'."
                raise ToolArgumentError(msg, field=key, hint=hint)
    return payload


__all__ = [
    "build_tool_spec",
    "build_validation_hint",
    "format_validation_error",
    "inline_json_schema_refs",
    "model_to_json_schema",
    "validate_args",
    "validate_raw_json_args",
]
