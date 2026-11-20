"""Generate TypeScript contract types from Pydantic models and verify TS parity.

Callers: CLI (`--check` / `--out`), developer tooling, and unit tests.
Constraints: Stdlib + pydantic + contracts; `--check` never mutates files.
"""

from __future__ import annotations

import argparse
import importlib
import json
import re
import sys
from collections.abc import Mapping, Sequence
from enum import StrEnum
from pathlib import Path
from types import ModuleType
from typing import Any

from pydantic import BaseModel

import packages.contracts as contracts_pkg

TS_NAME_ALIASES: dict[str, str] = {
    "TextBlock": "TextContentBlock",
    "ToolUseBlock": "ToolUseContentBlock",
    "ToolResultBlock": "ToolResultContentBlock",
    "ImageBlock": "ImageContentBlock",
}
TS_TYPE_ALIASES: dict[str, str] = {"TaskResponse": "Task"}
BACKEND_ONLY_FIELDS: dict[str, frozenset[str]] = {
    "LLMResponse": frozenset({"raw_id"}),
}
SKIP_PARITY_MODELS: frozenset[str] = frozenset(
    {
        "BaseEvent",
        "AgentStateSnapshot",
        "Checkpoint",
        "PendingAsk",
        "SubagentStateRef",
        "SubagentOutcome",
        "DeliverableSpec",
        "FinishValidation",
        "ToolCallRecord",
    }
)


def _lazy_check_config() -> bool:
    try:
        importlib.import_module("packages.config")
    except ImportError:
        return False
    return True


def _ref_name(ref: str) -> str:
    return ref.rsplit("/", maxsplit=1)[-1]


def schema_to_ts(schema: Mapping[str, Any]) -> str:
    """Convert a Pydantic JSON Schema node into a TypeScript type expression."""
    if "$ref" in schema:
        return _ref_name(str(schema["$ref"]))
    if "const" in schema:
        return json.dumps(schema["const"])
    if "enum" in schema:
        return " | ".join(json.dumps(v) for v in schema["enum"])

    for union_key in ("anyOf", "oneOf"):
        if union_key in schema:
            parts: list[str] = []
            for sub in schema[union_key]:
                ts = schema_to_ts(sub)
                if ts not in parts:
                    parts.append(ts)
            return " | ".join(parts) if parts else "unknown"

    kind = schema.get("type")
    if isinstance(kind, list):
        return " | ".join(schema_to_ts({"type": k}) for k in kind)
    if kind == "string":
        return "string"
    if kind in ("integer", "number"):
        return "number"
    if kind == "boolean":
        return "boolean"
    if kind == "null":
        return "null"
    if kind == "array":
        items = schema.get("items")
        inner = schema_to_ts(items) if isinstance(items, Mapping) else "unknown"
        return f"({inner})[]" if " | " in inner else f"{inner}[]"
    if kind == "object":
        addl = schema.get("additionalProperties")
        if isinstance(addl, Mapping):
            return f"Record<string, {schema_to_ts(addl)}>"
        return "Record<string, unknown>"
    return "unknown"


def enum_to_ts(enum_cls: type[StrEnum]) -> str:
    """Render a Python StrEnum subclass as a TypeScript string literal union."""
    members = [f'  | "{member.value}"' for member in enum_cls]
    body = "\n".join(members) if members else "  never"
    return f"export type {enum_cls.__name__} =\n{body};"


def model_to_ts_interface(model: type[BaseModel]) -> str:
    """Render a single Pydantic BaseModel as a TypeScript export interface."""
    schema = model.model_json_schema()
    props: Mapping[str, Mapping[str, Any]] = schema.get("properties", {})
    required = set(schema.get("required", []))
    lines = [f"export interface {model.__name__} {{"]
    for name, prop_schema in props.items():
        ts_type = schema_to_ts(prop_schema)
        opt = "" if name in required else "?"
        lines.append(f"  {name}{opt}: {ts_type};")
    lines.append("}")
    return "\n".join(lines)


def collect_contract_symbols(
    module: ModuleType = contracts_pkg,
) -> tuple[list[type[StrEnum]], list[type[BaseModel]]]:
    """Collect exported StrEnum and BaseModel classes from a contracts module."""
    enums: list[type[StrEnum]] = []
    models: list[type[BaseModel]] = []
    seen: set[type[Any]] = set()
    names = getattr(module, "__all__", None) or dir(module)
    for name in sorted(set(names)):
        obj = getattr(module, name, None)
        if not isinstance(obj, type) or obj in seen:
            continue
        seen.add(obj)
        if issubclass(obj, StrEnum):
            enums.append(obj)
        elif issubclass(obj, BaseModel) and obj is not BaseModel:
            models.append(obj)
    return enums, models


def render_ts_bundle(
    models: Sequence[type[BaseModel]],
    enums: Sequence[type[StrEnum]] = (),
) -> str:
    """Render TypeScript type and interface declarations for models and enums."""
    sections = [
        "// Auto-generated from Python Pydantic contracts by scripts/gen_ts_types.py."
    ]
    for enum_cls in enums:
        sections.append(enum_to_ts(enum_cls))
    for model in models:
        sections.append(model_to_ts_interface(model))
    return "\n\n".join(sections) + "\n"


def _parse_ts_interfaces(ts_text: str) -> dict[str, tuple[set[str], set[str]]]:
    raw: dict[str, tuple[set[str], set[str], str | None]] = {}
    pattern = re.compile(
        r"export interface (\w+)(?:<[^>]+>)?(?:\s+extends\s+(\w+))?\s*\{([^}]*)\}",
        re.S,
    )
    for match in pattern.finditer(ts_text):
        name, parent, body = match.group(1), match.group(2), match.group(3)
        all_fields: set[str] = set()
        required_fields: set[str] = set()
        for line in body.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith(("//", "*", "/*")):
                continue
            fm = re.match(r"([A-Za-z_]\w*)(\?)?:", stripped)
            if fm:
                fname = fm.group(1)
                all_fields.add(fname)
                if fm.group(2) is None:
                    required_fields.add(fname)
        raw[name] = (all_fields, required_fields, parent)

    resolved: dict[str, tuple[set[str], set[str]]] = {}
    for name, (fields, req, parent) in raw.items():
        merged_fields = set(fields)
        merged_req = set(req)
        if parent and parent in raw:
            merged_fields |= raw[parent][0]
            merged_req |= raw[parent][1]
        resolved[name] = (merged_fields, merged_req)
    return resolved


def check_ts_parity(
    ts_src_dir: Path,
    contracts_module: ModuleType = contracts_pkg,
) -> list[str]:
    """Verify field, enum, and version parity against contracts-ts."""
    _lazy_check_config()
    if not ts_src_dir.is_dir():
        return [f"Missing TypeScript contracts directory: {ts_src_dir}"]

    ts_files = sorted(ts_src_dir.glob("*.ts"))
    ts_text = "\n".join(p.read_text(encoding="utf-8") for p in ts_files)
    errors: list[str] = []

    py_ver = getattr(contracts_module, "CONTRACT_VERSION", None)
    ver_m = re.search(r'export const CONTRACT_VERSION = "([^"]+)"', ts_text)
    if ver_m is None or ver_m.group(1) != py_ver:
        ts_ver = ver_m.group(1) if ver_m else "<missing>"
        errors.append(f"CONTRACT_VERSION mismatch: py={py_ver!r} ts={ts_ver!r}")

    ev_m = re.search(r"export const EVENT_TYPES = \[(.*?)\] as const;", ts_text, re.S)
    py_events = {e.value for e in contracts_module.EventType}
    ts_events = set(re.findall(r'"([a-z0-9_]+)"', ev_m.group(1))) if ev_m else set()
    if py_events != ts_events:
        errors.append(
            f"EventType mismatch: py_only={sorted(py_events - ts_events)} "
            f"ts_only={sorted(ts_events - py_events)}"
        )

    err_m = re.search(r"export type ErrorCode =\s*([^;]+);", ts_text, re.S)
    py_err = {e.value for e in contracts_module.ErrorCode}
    ts_err = set(re.findall(r'"([A-Z0-9_]+)"', err_m.group(1))) if err_m else set()
    if py_err != ts_err:
        errors.append(
            f"ErrorCode mismatch: py_only={sorted(py_err - ts_err)} "
            f"ts_only={sorted(ts_err - py_err)}"
        )

    ts_ifaces = _parse_ts_interfaces(ts_text)
    _, models = collect_contract_symbols(contracts_module)
    for model in models:
        name = model.__name__
        if name in SKIP_PARITY_MODELS or (
            name.endswith("Event") and name not in {"BillingWebhookEvent"}
        ):
            continue
        ts_name = TS_NAME_ALIASES.get(name, name)
        ts_name = TS_TYPE_ALIASES.get(ts_name, ts_name)
        if ts_name not in ts_ifaces and f"{name}Payload" in ts_ifaces:
            ts_name = f"{name}Payload"
        if ts_name not in ts_ifaces:
            errors.append(f"Missing TS interface for Python model {name}")
            continue
        py_fields = set(model.model_fields.keys()) - BACKEND_ONLY_FIELDS.get(
            name, frozenset()
        )
        ts_all, ts_req = ts_ifaces[ts_name]
        missing_in_ts = sorted(py_fields - ts_all)
        extra_req_in_ts = sorted(ts_req - py_fields)
        if missing_in_ts:
            errors.append(f"{name} -> {ts_name} missing TS fields: {missing_in_ts}")
        if extra_req_in_ts:
            errors.append(
                f"{name} -> {ts_name} required TS fields missing in Py: "
                f"{extra_req_in_ts}"
            )
    return errors


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint supporting `--check` parity checks and `--out` TS generation."""
    parser = argparse.ArgumentParser(
        description="Generate or verify contracts-ts types"
    )
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parent.parent
    )
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--out", type=str, default=None)
    args = parser.parse_args(argv)

    root: Path = args.root.resolve()
    if args.out is not None:
        enums, models = collect_contract_symbols(contracts_pkg)
        rendered = render_ts_bundle(models, enums)
        if args.out == "-":
            sys.stdout.write(rendered)
        else:
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(rendered, encoding="utf-8")
        return 0

    ts_src = root / "packages" / "contracts-ts" / "src"
    errors = check_ts_parity(ts_src)
    if errors:
        for err in errors:
            print(f"PARITY ERROR: {err}", file=sys.stderr)
        return 1
    print(f"TS contract parity OK ({ts_src})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
