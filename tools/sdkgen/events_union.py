"""Generate discriminated event unions with unknown-variant fallback."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from tools.sdkgen.naming import format_field_name, format_type_name, normalize_lang


@dataclass(frozen=True)
class EventVariant:
    """Single SSE/stream event variant in the discriminated union."""

    name: str
    event_type: str
    fields: dict[str, str] = field(default_factory=dict)
    description: str = ""


DEFAULT_EVENT_VARIANTS: tuple[EventVariant, ...] = (
    EventVariant(
        "TaskCreated", "task.created", {"task_id": "string", "status": "string"}
    ),
    EventVariant("TaskStep", "task.step", {"task_id": "string", "step": "integer"}),
    EventVariant(
        "TaskMessage", "task.message", {"task_id": "string", "content": "string"}
    ),
    EventVariant(
        "TaskCompleted", "task.completed", {"task_id": "string", "output": "string"}
    ),
    EventVariant("TaskFailed", "task.failed", {"task_id": "string", "error": "string"}),
    EventVariant("Heartbeat", "heartbeat", {"ts": "string"}),
)

_INT_TYPES: dict[str, str] = {
    "python": "int",
    "ts": "number",
    "go": "int",
    "rust": "i64",
    "java": "int",
    "kotlin": "Int",
    "swift": "Int",
    "csharp": "int",
    "php": "int",
    "ruby": "Integer",
}
_STR_TYPES: dict[str, str] = {
    "python": "str",
    "ts": "string",
    "go": "string",
    "rust": "String",
    "java": "String",
    "kotlin": "String",
    "swift": "String",
    "csharp": "string",
    "php": "string",
    "ruby": "String",
}


def extract_event_variants(
    variants: Sequence[EventVariant] | None = None,
) -> list[EventVariant]:
    """Return provided event variants or the default platform event set."""
    return list(variants) if variants is not None else list(DEFAULT_EVENT_VARIANTS)


def _params(v: EventVariant, lang: str, fmt: str) -> str:
    table = {
        k: (_INT_TYPES[lang] if t == "integer" else _STR_TYPES[lang])
        for k, t in v.fields.items()
    }
    return ", ".join(
        fmt.format(n=format_field_name(k, lang), t=ty, k=k) for k, ty in table.items()
    )


def emit_events_union(variants: Sequence[EventVariant] | None, lang: str) -> str:
    """Emit a discriminated union of events with an unknown fallback variant."""
    c = normalize_lang(lang)
    items = extract_event_variants(variants)
    if c == "python":
        return _emit_python(items)
    if c == "ts":
        return _emit_ts(items)
    if c == "go":
        return _emit_go(items)
    if c == "rust":
        return _emit_rust(items)
    if c in {"java", "kotlin", "csharp"}:
        return _emit_jvm_clr(items, c)
    if c == "swift":
        cases = [
            f"    case {format_field_name(v.name, c)}({_params(v, c, '{n}: {t}')})"
            for v in items
        ]
        hdr = ["import Foundation", "", "public enum AgentEvent: Sendable {"]
        return "\n".join([*hdr, *cases, "    case unknown(type: String)", "}"]) + "\n"
    if c == "php":
        cls_lines = [
            f"final class {format_type_name(v.name, c)} implements AgentEvent "
            f"{{ public function eventType(): string {{ return '{v.event_type}'; }} }}"
            for v in items
        ]
        unk = (
            "final class UnknownEvent implements AgentEvent { "
            "public string $type = 'unknown'; "
            "public function eventType(): string { return $this->type; } }"
        )
        hdr = [
            "<?php",
            "declare(strict_types=1);",
            "namespace AgentSdk;",
            "interface AgentEvent { public function eventType(): string; }",
        ]
        return "\n".join([*hdr, *cls_lines, unk]) + "\n"
    body = [
        f"    {format_type_name(v.name, c)} = Struct.new("
        f":type, {' '.join(f':{format_field_name(k, c)}' for k in v.fields)})"
        for v in items
    ]
    unk = "    UnknownEvent = Struct.new(:type, :raw)"
    return (
        "\n".join(["module AgentSdk", "  module Events", *body, unk, "  end", "end"])
        + "\n"
    )


def _emit_python(items: list[EventVariant]) -> str:
    lines = [
        "from __future__ import annotations",
        "from dataclasses import dataclass, field",
        "from typing import Any, Literal, Union",
        "",
    ]
    names: list[str] = []
    for v in items:
        cls = format_type_name(v.name, "python")
        names.append(cls)
        lines.extend(["@dataclass(frozen=True)", f"class {cls}:"])
        lines.append(f"    type: Literal[{v.event_type!r}] = {v.event_type!r}")
        for fn, ft in v.fields.items():
            py_t = "int" if ft == "integer" else "str"
            d = "0" if py_t == "int" else "''"
            name = format_field_name(fn, "python")
            lines.append(f"    {name}: {py_t} = {d}")
        lines.append("")
    lines.extend(
        [
            "@dataclass(frozen=True)",
            "class UnknownEvent:",
            "    type: str = 'unknown'",
            "    raw: dict[str, Any] = field(default_factory=dict)",
            "",
            f"AgentEvent = Union[{', '.join(names)}, UnknownEvent]",
            "",
            "def parse_event(payload: dict[str, Any]) -> AgentEvent:",
            "    kind = str(payload.get('type', ''))",
        ]
    )
    for v, c in zip(items, names, strict=True):
        lines.append(f"    if kind == {v.event_type!r}: return {c}()")
    lines.append("    return UnknownEvent(type=kind or 'unknown', raw=dict(payload))")
    return "\n".join(lines) + "\n"


def _emit_ts(items: list[EventVariant]) -> str:
    lines: list[str] = []
    names: list[str] = []
    for v in items:
        cls = format_type_name(v.name, "ts")
        names.append(cls)
        ps = _params(v, "ts", "{n}: {t}")
        lines.append(f"export interface {cls} {{ type: '{v.event_type}'; {ps} }}")
    lines.append("export interface UnknownEvent { type: string; raw: unknown; }")
    lines.append(f"export type AgentEvent = {' | '.join(names)} | UnknownEvent;")
    return "\n".join(lines) + "\n"


def _emit_go(items: list[EventVariant]) -> str:
    lines = ["package agentsdk", "", "type AgentEvent interface { EventType() string }"]
    for v in items:
        cls = format_type_name(v.name, "go")
        lines.extend([f"type {cls} struct {{", '\tType string `json:"type"`'])
        for k, t in v.fields.items():
            gn = format_field_name(k, "go")
            gt = "int" if t == "integer" else "string"
            lines.append(f'\t{gn} {gt} `json:"{k}"`')
        lines.extend(
            ["}", f"func (e {cls}) EventType() string {{ return {v.event_type!r} }}"]
        )
    lines.extend(
        [
            'type UnknownEvent struct { Type string `json:"type"` }',
            "func (e UnknownEvent) EventType() string { return e.Type }",
        ]
    )
    return "\n".join(lines) + "\n"


def _emit_rust(items: list[EventVariant]) -> str:
    lines = [
        "use serde::{Deserialize, Serialize};",
        "#[derive(Debug, Clone, Serialize, Deserialize)]",
        '#[serde(tag = "type")]',
        "pub enum AgentEvent {",
    ]
    for v in items:
        cls = format_type_name(v.name, "rust")
        ps = _params(v, "rust", "{n}: {t}")
        lines.extend(
            [f'    #[serde(rename = "{v.event_type}")]', f"    {cls} {{ {ps} }},"]
        )
    lines.extend(["    #[serde(other)]", "    Unknown,", "}"])
    return "\n".join(lines) + "\n"


def _emit_jvm_clr(items: list[EventVariant], lang: str) -> str:
    if lang == "java":
        perm = ", ".join(
            [format_type_name(v.name, lang) for v in items] + ["UnknownEvent"]
        )
        lines = [
            "package dev.agent.sdk;",
            f"public sealed interface AgentEvent permits {perm} {{",
        ]
        for v in items:
            cls = format_type_name(v.name, lang)
            ps = _params(v, lang, "{t} {n}")
            lines.append(f"    record {cls}({ps}) implements AgentEvent {{}}")
        lines.extend(
            ["    record UnknownEvent(String type) implements AgentEvent {}", "}"]
        )
        return "\n".join(lines) + "\n"
    if lang == "kotlin":
        lines = [
            "package dev.agent.sdk",
            "sealed interface AgentEvent { val type: String",
        ]
        for v in items:
            cls = format_type_name(v.name, lang)
            ps = _params(v, lang, "val {n}: {t}")
            et = v.event_type
            lines.append(
                f'    data class {cls}(override val type: String = "{et}", {ps})'
            )
        lines.extend(
            ["    data class UnknownEvent(override val type: String) : AgentEvent", "}"]
        )
        return "\n".join(lines) + "\n"
    lines = ["namespace Agent.Sdk;", "public abstract record AgentEvent(string Type);"]
    for v in items:
        cls = format_type_name(v.name, lang)
        ps = _params(v, lang, "{t} {n}")
        lines.append(
            f'public sealed record {cls}({ps}) : AgentEvent("{v.event_type}");'
        )
    lines.append(
        "public sealed record UnknownEvent(string RawType) : AgentEvent(RawType);"
    )
    return "\n".join(lines) + "\n"
