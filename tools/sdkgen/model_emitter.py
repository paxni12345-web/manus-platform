"""Emit idiomatic SDK model definitions across all supported languages."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from tools.sdkgen.naming import (
    SUPPORTED_LANGUAGES,
    format_field_name,
    format_type_name,
    normalize_lang,
)
from tools.sdkgen.openapi_loader import (
    NormalizedSpec,
    SchemaField,
    normalize_spec,
)

_TYPES = ("string", "integer", "number", "boolean", "object", "any")
_PRIM_ROWS: dict[str, tuple[str, ...]] = {
    "python": ("str", "int", "float", "bool", "dict[str, Any]", "Any"),
    "ts": (
        "string",
        "number",
        "number",
        "boolean",
        "Record<string, unknown>",
        "unknown",
    ),
    "go": ("string", "int64", "float64", "bool", "map[string]any", "any"),
    "rust": ("String", "i64", "f64", "bool", "serde_json::Value", "serde_json::Value"),
    "java": ("String", "long", "double", "boolean", "Map<String, Object>", "Object"),
    "kotlin": ("String", "Long", "Double", "Boolean", "Map<String, Any?>", "Any?"),
    "swift": ("String", "Int64", "Double", "Bool", "[String: Any]", "Any"),
    "csharp": (
        "string",
        "long",
        "double",
        "bool",
        "Dictionary<string, object>",
        "object",
    ),
    "php": ("string", "int", "float", "bool", "array", "mixed"),
    "ruby": ("String", "Integer", "Float", "Boolean", "Hash", "Object"),
}
_PRIMITIVES = {
    lang: dict(zip(_TYPES, row, strict=True)) for lang, row in _PRIM_ROWS.items()
}
_HEADERS: dict[str, list[str]] = {
    "python": [
        "from __future__ import annotations",
        "from dataclasses import dataclass",
        "from enum import Enum",
        "from typing import Any, Union",
        "",
    ],
    "ts": [],
    "go": ["package agentsdk", ""],
    "rust": ["use serde::{Deserialize, Serialize};", ""],
    "java": ["package dev.agent.sdk;", "import java.util.*;", ""],
    "kotlin": ["package dev.agent.sdk", ""],
    "swift": ["import Foundation", ""],
    "csharp": ["using System.Collections.Generic;", "namespace Agent.Sdk;", ""],
    "php": ["<?php", "declare(strict_types=1);", "namespace AgentSdk;", ""],
    "ruby": ["module AgentSdk", "  module Models"],
}


def _map_type(field: SchemaField, lang: str) -> str:
    table = _PRIMITIVES[lang]
    if field.field_type == "array":
        it = table.get(
            field.items_type or "any", format_type_name(field.items_type or "Any", lang)
        )
        arr = {
            "python": f"list[{it}]",
            "ts": f"{it}[]",
            "go": f"[]{it}",
            "rust": f"Vec<{it}>",
            "swift": f"[{it}]",
            "php": "array",
            "ruby": f"Array<{it}>",
        }
        base = arr.get(lang, f"List<{it}>")
    elif field.ref_name:
        base = format_type_name(field.ref_name, lang)
    elif "|" in field.field_type:
        parts = [
            table.get(p.strip(), format_type_name(p.strip(), lang))
            for p in field.field_type.split("|")
        ]
        base = " | ".join(parts) if lang in {"python", "ts", "php"} else table["any"]
    else:
        base = table.get(field.field_type, format_type_name(field.field_type, lang))
    if not field.nullable and field.required:
        return base
    if lang in {"python", "ts"}:
        return f"{base} | {'None' if lang == 'python' else 'null'}"
    if lang == "go":
        return f"*{base}" if not base.startswith(("*", "[]", "map[")) else base
    if lang == "rust":
        return f"Option<{base}>"
    if lang in {"kotlin", "swift", "csharp"}:
        return f"{base}?"
    return f"?{base}" if lang == "php" and base != "mixed" else base


def emit_models(spec: NormalizedSpec | Mapping[str, Any], lang: str) -> str:
    """Emit idiomatic model, enum, and union definitions for the target language."""
    c = normalize_lang(lang)
    norm = spec if isinstance(spec, NormalizedSpec) else normalize_spec(spec)
    lines = list(_HEADERS[c])
    for name in sorted(norm.schemas):
        s = norm.schemas[name]
        tn = format_type_name(s.name, c)
        if s.kind == "enum":
            lines.extend(_emit_enum(tn, s.enum_values, c))
        elif s.kind == "union":
            lines.extend(_emit_union(tn, s.variants, c))
        else:
            lines.extend(_emit_struct(tn, list(s.fields.values()), c))
    if c == "ruby":
        lines.extend(["  end", "end"])
    return "\n".join(lines) + "\n"


def emit_all_languages(spec: NormalizedSpec | Mapping[str, Any]) -> dict[str, str]:
    """Emit models for all supported SDK languages."""
    norm = spec if isinstance(spec, NormalizedSpec) else normalize_spec(spec)
    return {lang: emit_models(norm, lang) for lang in SUPPORTED_LANGUAGES}


def _emit_enum(tn: str, vals: tuple[str, ...], c: str) -> list[str]:
    if c == "python":
        return [
            f"class {tn}(str, Enum):",
            *[f"    {format_field_name(v, c).upper()} = {v!r}" for v in vals],
            "",
        ]
    if c == "ts":
        return [f"export type {tn} = {' | '.join(repr(v) for v in vals) or 'string'};"]
    if c == "ruby":
        return [f"    {tn} = [{', '.join(repr(v) for v in vals)}].freeze"]
    if c == "go":
        return [
            f"type {tn} string",
            *[f"const {tn}{format_type_name(v, c)} {tn} = {v!r}" for v in vals],
        ]
    if c == "rust":
        return [
            "#[derive(Debug, Clone, Serialize, Deserialize)]",
            f"pub enum {tn} {{",
            *[f"    {format_type_name(v, c)}," for v in vals],
            "}",
        ]
    if c in {"java", "kotlin", "csharp"}:
        kw = {"java": "public enum", "kotlin": "enum class", "csharp": "public enum"}[c]
        items = ", ".join(format_type_name(v, c) for v in vals) or "Unknown"
        return [f"{kw} {tn} {{ {items} }}"]
    if c == "swift":
        return [
            f"public enum {tn}: String, Codable {{",
            *[f'    case {format_field_name(v, c)} = "{v}"' for v in vals],
            "}",
        ]
    return [
        f"enum {tn}: string {{",
        *[f"    case {format_type_name(v, c)} = '{v}';" for v in vals],
        "}",
    ]


def _emit_union(tn: str, variants: tuple[str, ...], c: str) -> list[str]:
    if c == "python":
        opts = ", ".join(format_type_name(v, c) for v in variants) or "Any"
        return [f"{tn} = Union[{opts}]", ""]
    if c == "ts":
        opts = " | ".join(format_type_name(v, c) for v in variants) or "unknown"
        return [f"export type {tn} = {opts};"]
    if c == "rust":
        vs = [
            f"    {format_type_name(v, c)}({format_type_name(v, c)})," for v in variants
        ]
        return [
            "#[derive(Debug, Clone, Serialize, Deserialize)]",
            "#[serde(untagged)]",
            f"pub enum {tn} {{",
            *vs,
            "}",
        ]
    if c == "swift":
        vs = [
            f"    case {format_field_name(v, c)}({format_type_name(v, c)})"
            for v in variants
        ]
        return [f"public enum {tn} {{", *vs, "}"]
    tpl = {
        "go": f"type {tn} any",
        "java": f"public interface {tn} {{}}",
        "kotlin": f"sealed interface {tn}",
        "csharp": f"public abstract record {tn};",
        "php": f"interface {tn} {{}}",
        "ruby": f"    {tn} = Object",
    }
    return [tpl[c]]


def _emit_struct(tn: str, fields: list[SchemaField], c: str) -> list[str]:
    if c == "python":
        ordered = sorted(fields, key=lambda x: (not x.required, x.name))
        body = [
            f"    {format_field_name(f.name, c)}: {_map_type(f, c)}"
            f"{'' if (f.required and not f.nullable) else ' = None'}"
            for f in ordered
        ] or ["    pass"]
        return ["@dataclass", f"class {tn}:", *body, ""]
    pairs = [
        (format_field_name(f.name, c), _map_type(f, c), f.name, f.required)
        for f in fields
    ]
    if c == "ts":
        return [
            f"export interface {tn} {{",
            *[f"  {fn}{'' if req else '?'}: {mt};" for fn, mt, _, req in pairs],
            "}",
        ]
    if c == "ruby":
        if not pairs:
            return [f"    class {tn}; end"]
        flds = ", ".join(f":{fn}" for fn, _, _, _ in pairs)
        return [f"    {tn} = Struct.new({flds}, keyword_init: true)"]
    if c == "go":
        return [
            f"type {tn} struct {{",
            *[f'\t{fn} {mt} `json:"{raw}"`' for fn, mt, raw, _ in pairs],
            "}",
        ]
    if c == "rust":
        return [
            "#[derive(Debug, Clone, Serialize, Deserialize)]",
            f"pub struct {tn} {{",
            *[f"    pub {fn}: {mt}," for fn, mt, _, _ in pairs],
            "}",
        ]
    if c in {"java", "csharp"}:
        ps = ", ".join(f"{mt} {fn}" for fn, mt, _, _ in pairs)
        return (
            [f"public record {tn}({ps}) {{}}"]
            if c == "java"
            else [f"public sealed record {tn}({ps});"]
        )
    if c == "kotlin":
        ps = ", ".join(f"val {fn}: {mt}" for fn, mt, _, _ in pairs)
        return [f"data class {tn}({ps})" if pairs else f"class {tn}"]
    if c == "swift":
        return [
            f"public struct {tn}: Codable {{",
            *[f"    public let {fn}: {mt}" for fn, mt, _, _ in pairs],
            "}",
        ]
    return [
        f"final class {tn} {{",
        *[f"    public {mt} ${fn};" for fn, mt, _, _ in pairs],
        "}",
    ]
