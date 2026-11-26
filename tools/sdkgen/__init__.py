"""Multi-language SDK code generator from OpenAPI specifications."""

from __future__ import annotations

from tools.sdkgen.events_union import (
    DEFAULT_EVENT_VARIANTS,
    EventVariant,
    emit_events_union,
    extract_event_variants,
)
from tools.sdkgen.model_emitter import emit_models
from tools.sdkgen.naming import (
    SUPPORTED_LANGUAGES,
    format_field_name,
    format_method_name,
    format_type_name,
    normalize_lang,
    safe_identifier,
    to_camel_case,
    to_pascal_case,
    to_snake_case,
)
from tools.sdkgen.openapi_loader import (
    BreakingChange,
    NormalizedSpec,
    OperationSpec,
    SchemaField,
    SchemaSpec,
    diff_specs,
    load_openapi,
    normalize_spec,
)
from tools.sdkgen.resource_emitter import emit_resources

__all__ = [
    "BreakingChange",
    "DEFAULT_EVENT_VARIANTS",
    "EventVariant",
    "NormalizedSpec",
    "OperationSpec",
    "SUPPORTED_LANGUAGES",
    "SchemaField",
    "SchemaSpec",
    "diff_specs",
    "emit_events_union",
    "emit_models",
    "emit_resources",
    "extract_event_variants",
    "format_field_name",
    "format_method_name",
    "format_type_name",
    "load_openapi",
    "normalize_lang",
    "normalize_spec",
    "safe_identifier",
    "to_camel_case",
    "to_pascal_case",
    "to_snake_case",
]
