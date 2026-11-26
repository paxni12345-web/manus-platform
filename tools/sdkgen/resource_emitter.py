"""Emit idiomatic SDK resource clients from normalized OpenAPI operations."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from typing import Any

from tools.sdkgen.naming import (
    format_field_name,
    format_method_name,
    format_type_name,
    normalize_lang,
)
from tools.sdkgen.openapi_loader import NormalizedSpec, OperationSpec, normalize_spec


def _group_operations(spec: NormalizedSpec) -> dict[str, list[OperationSpec]]:
    grouped: dict[str, list[OperationSpec]] = defaultdict(list)
    for op in spec.operations:
        grouped[op.tag.lower()].append(op)
    return {
        k: sorted(grouped[k], key=lambda o: (o.path, o.method, o.operation_id))
        for k in sorted(grouped)
    }


def _op_params(op: OperationSpec, lang: str) -> list[str]:
    params: list[str] = [format_field_name(p, lang) for p in op.path_params]
    params.extend(format_field_name(q, lang) for q in op.query_params)
    if op.request_schema:
        params.append(format_field_name("body", lang))
    if op.supports_idempotency:
        params.append(format_field_name("idempotency_key", lang))
    return params


def emit_resources(
    spec: NormalizedSpec | Mapping[str, Any], lang: str
) -> dict[str, str]:
    """Emit resource client source files keyed by resource tag for target language."""
    canonical = normalize_lang(lang)
    norm = spec if isinstance(spec, NormalizedSpec) else normalize_spec(spec)
    grouped = _group_operations(norm)
    return {tag: _emit_resource(tag, ops, canonical) for tag, ops in grouped.items()}


def _emit_resource(tag: str, ops: list[OperationSpec], lang: str) -> str:
    cls = format_type_name(f"{tag}_api", lang)
    if lang == "python":
        return _emit_python(cls, ops)
    if lang == "ts":
        return _emit_ts(cls, ops)
    if lang == "go":
        return _emit_go(cls, ops)
    if lang == "rust":
        return _emit_rust(cls, ops)
    if lang == "java":
        return _emit_java(cls, ops)
    if lang == "kotlin":
        return _emit_kotlin(cls, ops)
    if lang == "swift":
        return _emit_swift(cls, ops)
    if lang == "csharp":
        return _emit_csharp(cls, ops)
    if lang == "php":
        return _emit_php(cls, ops)
    return _emit_ruby(cls, ops)


def _emit_python(cls: str, ops: list[OperationSpec]) -> str:
    lines = [
        "from __future__ import annotations",
        "from typing import Any",
        "",
        f"class {cls}:",
        "    def __init__(self, client: Any) -> None:",
        "        self._client = client",
        "",
    ]
    for op in ops:
        m = format_method_name(op.operation_id, "python")
        args = ["self"] + [f"{p}: Any = None" for p in _op_params(op, "python")]
        doc = op.summary or f"{op.method} {op.path}"
        lines.append(f"    def {m}({', '.join(args)}) -> Any:")
        meta = f"idempotency={op.supports_idempotency}, paginated={op.is_paginated}"
        lines.append(f'        """{doc} ({meta})."""')
        lines.append(f"        return self._client.request({op.method!r}, {op.path!r})")
        lines.append("")
    return "\n".join(lines)


def _emit_ts(cls: str, ops: list[OperationSpec]) -> str:
    lines = [f"export class {cls} {{"]
    for op in ops:
        m = format_method_name(op.operation_id, "ts")
        args = ", ".join(f"{p}?: unknown" for p in _op_params(op, "ts"))
        lines.append(f"  /** {op.summary or op.path} */")
        ret = f"{{ method: '{op.method}', path: '{op.path}' }}"
        lines.append(f"  async {m}({args}): Promise<unknown> {{ return {ret}; }}")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _emit_go(cls: str, ops: list[OperationSpec]) -> str:
    lines = ["package agentsdk", "", f"type {cls} struct{{}}"]
    for op in ops:
        m = format_method_name(op.operation_id, "go")
        args = ", ".join(f"{p} any" for p in _op_params(op, "go"))
        lines.append(
            f"// {m} invokes {op.method} {op.path} (paginated={op.is_paginated})"
        )
        lines.append(f"func (a *{cls}) {m}({args}) error {{ return nil }}")
    return "\n".join(lines) + "\n"


def _emit_rust(cls: str, ops: list[OperationSpec]) -> str:
    lines = [f"pub struct {cls};", "", f"impl {cls} {{"]
    for op in ops:
        m = format_method_name(op.operation_id, "rust")
        args = ", ".join(
            ["&self"] + [f"_{p}: Option<&str>" for p in _op_params(op, "rust")]
        )
        lines.append(f"    /// {op.method} {op.path}")
        lines.append(f"    pub fn {m}({args}) -> Result<(), String> {{ Ok(()) }}")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _emit_java(cls: str, ops: list[OperationSpec]) -> str:
    lines = ["package dev.agent.sdk;", "", f"public class {cls} {{"]
    for op in ops:
        m = format_method_name(op.operation_id, "java")
        args = ", ".join(f"Object {p}" for p in _op_params(op, "java"))
        lines.append(f"    /** {op.method} {op.path} */")
        lines.append(f"    public Object {m}({args}) {{ return null; }}")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _emit_kotlin(cls: str, ops: list[OperationSpec]) -> str:
    lines = ["package dev.agent.sdk", "", f"class {cls} {{"]
    for op in ops:
        m = format_method_name(op.operation_id, "kotlin")
        args = ", ".join(f"{p}: Any? = null" for p in _op_params(op, "kotlin"))
        lines.append(f"    fun {m}({args}): Any? = null // {op.method} {op.path}")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _emit_swift(cls: str, ops: list[OperationSpec]) -> str:
    lines = ["import Foundation", "", f"public struct {cls} {{"]
    for op in ops:
        m = format_method_name(op.operation_id, "swift")
        args = ", ".join(f"{p}: Any? = nil" for p in _op_params(op, "swift"))
        lines.append(f"    // {op.method} {op.path}")
        lines.append(
            f"    public func {m}({args}) async throws -> Any? {{ return nil }}"
        )
    lines.append("}")
    return "\n".join(lines) + "\n"


def _emit_csharp(cls: str, ops: list[OperationSpec]) -> str:
    lines = ["namespace Agent.Sdk;", "", f"public sealed class {cls} {{"]
    for op in ops:
        m = format_method_name(op.operation_id, "csharp")
        args = ", ".join(f"object? {p} = null" for p in _op_params(op, "csharp"))
        lines.append(f"    /// <summary>{op.method} {op.path}</summary>")
        lines.append(f"    public object? {m}({args}) => null;")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _emit_php(cls: str, ops: list[OperationSpec]) -> str:
    lines = [
        "<?php",
        "declare(strict_types=1);",
        "namespace AgentSdk;",
        "",
        f"final class {cls} {{",
    ]
    for op in ops:
        m = format_method_name(op.operation_id, "php")
        args = ", ".join(f"mixed ${p} = null" for p in _op_params(op, "php"))
        lines.append(f"    // {op.method} {op.path}")
        lines.append(f"    public function {m}({args}): mixed {{ return null; }}")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _emit_ruby(cls: str, ops: list[OperationSpec]) -> str:
    lines = ["module AgentSdk", f"  class {cls}"]
    for op in ops:
        m = format_method_name(op.operation_id, "ruby")
        args = ", ".join(f"{p}: nil" for p in _op_params(op, "ruby"))
        sig = f"({args})" if args else ""
        lines.append(f"    def {m}{sig} # {op.method} {op.path}")
        lines.append("      nil")
        lines.append("    end")
    lines.extend(["  end", "end"])
    return "\n".join(lines) + "\n"
