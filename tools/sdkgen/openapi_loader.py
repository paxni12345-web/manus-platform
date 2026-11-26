"""Load, normalize, and detect breaking changes in OpenAPI specifications."""

from __future__ import annotations

import importlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

_HTTP_METHODS = frozenset({"get", "post", "put", "patch", "delete", "head", "options"})


@dataclass(frozen=True)
class SchemaField:
    """Normalized field inside an OpenAPI object schema."""

    name: str
    field_type: str
    required: bool = False
    nullable: bool = False
    enum_values: tuple[str, ...] = ()
    items_type: str | None = None
    ref_name: str | None = None


@dataclass(frozen=True)
class SchemaSpec:
    """Normalized component schema definition."""

    name: str
    kind: str = "object"
    fields: dict[str, SchemaField] = field(default_factory=dict)
    enum_values: tuple[str, ...] = ()
    variants: tuple[str, ...] = ()
    discriminator: str | None = None
    description: str = ""


@dataclass(frozen=True)
class OperationSpec:
    """Normalized HTTP operation from OpenAPI paths."""

    operation_id: str
    method: str
    path: str
    tag: str
    summary: str = ""
    path_params: tuple[str, ...] = ()
    query_params: tuple[str, ...] = ()
    request_schema: str | None = None
    response_schemas: dict[str, str] = field(default_factory=dict)
    is_paginated: bool = False
    supports_idempotency: bool = False


@dataclass(frozen=True)
class NormalizedSpec:
    """Normalized representation of an OpenAPI specification."""

    title: str
    version: str
    schemas: dict[str, SchemaSpec]
    operations: list[OperationSpec]


@dataclass(frozen=True)
class BreakingChange:
    """Represents a backward-incompatible change between two OpenAPI specs."""

    kind: str
    location: str
    detail: str


def load_openapi(
    source: str | Path | Mapping[str, Any] = "apps.api.main:create_app",
) -> dict[str, Any]:
    """Load an OpenAPI dictionary from a mapping, file path, or module:attr."""
    if isinstance(source, Mapping):
        return dict(source)
    if isinstance(source, Path) or (isinstance(source, str) and ":" not in source):
        p = Path(source)
        raw = p.read_text(encoding="utf-8")
        data = (
            yaml.safe_load(raw)
            if p.suffix.lower() in {".yaml", ".yml"}
            else json.loads(raw)
        )
        if not isinstance(data, Mapping):
            raise TypeError(f"Expected mapping in {p}")
        return dict(data)
    m, a = source.split(":", 1)
    obj = getattr(importlib.import_module(m), a)
    schema = (obj if hasattr(obj, "openapi") else obj()).openapi()
    if not isinstance(schema, Mapping):
        raise TypeError("Expected OpenAPI mapping")
    return dict(schema)


def _ref_name(node: Mapping[str, Any]) -> str | None:
    ref = node.get("$ref")
    return ref.rsplit("/", 1)[-1] if isinstance(ref, str) and "/" in ref else None


def _resolve_field(prop: Mapping[str, Any]) -> tuple[str, bool, str | None, str | None]:
    if ref := _ref_name(prop):
        return ref, False, None, ref
    nullable = bool(prop.get("nullable", False))
    if isinstance(ao := prop.get("anyOf"), list):
        nn: list[str] = []
        for s in ao:
            if not isinstance(s, Mapping):
                continue
            if s.get("type") == "null":
                nullable = True
            elif r := _ref_name(s) or s.get("type"):
                nn.append(str(r))
        return " | ".join(nn) or "any", nullable, None, nn[0] if len(nn) == 1 else None
    rt, items = str(prop.get("type", "any")), prop.get("items")
    it = (
        (_ref_name(items) or str(items.get("type", "any")))
        if rt == "array" and isinstance(items, Mapping)
        else None
    )
    return rt, nullable, it, None


def _parse_schema(name: str, node: Mapping[str, Any]) -> SchemaSpec:
    desc = str(node.get("description", ""))
    if isinstance(ev := node.get("enum"), list):
        return SchemaSpec(name, "enum", enum_values=tuple(str(v) for v in ev))
    if isinstance(un := node.get("oneOf") or node.get("anyOf"), list):
        vs = tuple(
            _ref_name(v) or str(v.get("type", "any"))
            for v in un
            if isinstance(v, Mapping)
        )
        disc = node.get("discriminator", {})
        dp = disc.get("propertyName") if isinstance(disc, Mapping) else None
        return SchemaSpec(
            name, "union", variants=vs, discriminator=str(dp) if dp else None
        )
    req_raw = node.get("required", [])
    req = {str(r) for r in req_raw} if isinstance(req_raw, list) else set()
    props = node.get("properties", {})
    fields: dict[str, SchemaField] = {}
    if isinstance(props, Mapping):
        for fn in sorted(props):
            if isinstance(p := props[fn], Mapping):
                ft, nl, it, rn = _resolve_field(p)
                pev = p.get("enum")
                evs = tuple(str(e) for e in pev) if isinstance(pev, list) else ()
                fields[fn] = SchemaField(fn, ft, fn in req, nl, evs, it, rn)
    return SchemaSpec(name, "object", fields=fields, description=desc)


def _content_schema(node: Any) -> str | None:
    if not isinstance(node, Mapping) or not isinstance(node.get("content"), Mapping):
        return None
    for m in node["content"].values():
        if isinstance(m, Mapping) and isinstance(m.get("schema"), Mapping):
            return _ref_name(m["schema"]) or str(m["schema"].get("type", "any"))
    return None


def _parse_operations(paths: Mapping[str, Any]) -> list[OperationSpec]:
    ops: list[OperationSpec] = []
    for path in sorted(paths):
        if not isinstance(item := paths[path], Mapping):
            continue
        seg = [s for s in path.split("/") if s and not s.startswith("{")]
        seg = [s for s in seg if s not in {"v1", "api"}]
        for method in sorted(item):
            op = item[method]
            if method.lower() not in _HTTP_METHODS or not isinstance(op, Mapping):
                continue
            tags = op.get("tags", [])
            tag = (
                str(tags[0])
                if isinstance(tags, list) and tags
                else (seg[0] if seg else "default")
            )
            op_id = str(op.get("operationId") or f"{method.lower()}_{path}")
            rp = op.get("parameters")
            ps = (
                [p for p in rp if isinstance(p, Mapping)]
                if isinstance(rp, list)
                else []
            )
            pp = tuple(str(p.get("name", "")) for p in ps if p.get("in") == "path")
            qp = tuple(str(p.get("name", "")) for p in ps if p.get("in") == "query")
            hdrs = {
                str(p.get("name", "")).lower() for p in ps if p.get("in") == "header"
            }
            rr = op.get("responses", {})
            resps = {
                str(c): (_content_schema(rr[c]) or "void")
                for c in (sorted(rr) if isinstance(rr, Mapping) else [])
            }
            idem = "idempotency-key" in hdrs or method.lower() in {
                "post",
                "put",
                "patch",
            }
            pag = "cursor" in qp or "next_cursor" in str(resps)
            req_s = _content_schema(op.get("requestBody"))
            op_obj = OperationSpec(
                op_id,
                method.upper(),
                path,
                tag,
                str(op.get("summary", "")),
                pp,
                qp,
                req_s,
                resps,
                pag,
                idem,
            )
            ops.append(op_obj)
    return ops


def normalize_spec(raw: Mapping[str, Any]) -> NormalizedSpec:
    """Normalize raw OpenAPI dictionary into schemas and operations."""
    info = raw.get("info", {})
    ok_info = isinstance(info, Mapping)
    title = str(info.get("title", "Agent SDK")) if ok_info else "Agent SDK"
    ver = str(info.get("version", "0.1.0")) if ok_info else "0.1.0"
    rs = raw.get("components", {}).get("schemas", {})
    schemas = (
        {n: _parse_schema(n, rs[n]) for n in sorted(rs) if isinstance(rs[n], Mapping)}
        if isinstance(rs, Mapping)
        else {}
    )
    paths = raw.get("paths", {})
    ops = _parse_operations(paths) if isinstance(paths, Mapping) else []
    return NormalizedSpec(title, ver, schemas, ops)


def _is_narrowed(old_f: SchemaField, new_f: SchemaField) -> bool:
    if (old_f.nullable and not new_f.nullable) or old_f.field_type != new_f.field_type:
        return True
    return bool(
        old_f.enum_values
        and new_f.enum_values
        and not set(old_f.enum_values).issubset(set(new_f.enum_values))
    )


def diff_specs(old: Mapping[str, Any], new: Mapping[str, Any]) -> list[BreakingChange]:
    """Compare two OpenAPI specs and return detected backward-incompatible changes."""
    old_n, new_n = normalize_spec(old), normalize_spec(new)
    changes: list[BreakingChange] = []
    bc = BreakingChange
    new_ops = {(op.method, op.path): op for op in new_n.operations}
    for op in old_n.operations:
        key, loc = (op.method, op.path), f"{op.method} {op.path}"
        if key not in new_ops:
            changes.append(bc("removed_operation", loc, op.operation_id))
            continue
        for st, old_r in op.response_schemas.items():
            nr = new_ops[key].response_schemas.get(st)
            if st.startswith("2") and nr is None:
                changes.append(bc("removed_status_code", f"{loc} [{st}]", st))
            elif st.startswith("2") and nr != old_r:
                changes.append(
                    bc("changed_response_type", f"{loc} [{st}]", f"{old_r}->{nr}")
                )
    for name, old_s in old_n.schemas.items():
        if name not in new_n.schemas:
            changes.append(bc("removed_schema", name, name))
            continue
        new_f = new_n.schemas[name].fields
        for fname, old_f in old_s.fields.items():
            nf = new_f.get(fname)
            if nf is None:
                changes.append(bc("removed_field", f"{name}.{fname}", fname))
            elif _is_narrowed(old_f, nf):
                changes.append(
                    bc(
                        "narrowed_field_type",
                        f"{name}.{fname}",
                        f"{old_f.field_type}->{nf.field_type}",
                    )
                )
    return changes
