"""Export the FastAPI OpenAPI JSON schema for docs generation and TypeScript clients.

Callers: Developer CLI, CI API drift check (--check), and client codegen pipelines.
Constraints: Imports apps.api.main lazily to avoid upward static script dependencies.
"""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

DEFAULT_TARGET = "apps.api.main:create_app"
DEFAULT_OUT = Path("docs/api/openapi.json")


def _try_load_config_version() -> str | None:
    try:
        contracts_ver = importlib.import_module("packages.contracts.version")
        return str(getattr(contracts_ver, "CONTRACT_VERSION", "1.0.0"))
    except Exception:
        return None


def load_app(target: str = DEFAULT_TARGET) -> Any:
    """Resolve a module:attr FastAPI app instance or zero-arg app factory."""
    if ":" not in target:
        raise ValueError(f"App target must use 'module:attr' format, got {target!r}")
    module_name, attr_name = target.split(":", 1)
    if not module_name or not attr_name:
        raise ValueError(f"Invalid app target {target!r}")

    module = importlib.import_module(module_name)
    obj = getattr(module, attr_name)
    app = obj if hasattr(obj, "openapi") else obj()
    if not hasattr(app, "openapi") or not callable(app.openapi):
        raise TypeError(f"Resolved object from {target!r} does not expose .openapi()")
    return app


def extract_openapi_schema(app: Any) -> dict[str, Any]:
    """Generate and validate an OpenAPI dictionary from a FastAPI-like app."""
    schema = app.openapi()
    if not isinstance(schema, Mapping):
        raise TypeError(f"Expected OpenAPI schema mapping, got {type(schema).__name__}")
    return dict(schema)


def serialize_openapi(schema: Mapping[str, Any], *, indent: int = 2) -> str:
    """Serialize an OpenAPI schema mapping to deterministic formatted UTF-8 JSON."""
    return json.dumps(dict(schema), indent=indent, ensure_ascii=False) + "\n"


def dump_openapi(
    *,
    target: str = DEFAULT_TARGET,
    out_path: Path | None = DEFAULT_OUT,
    check: bool = False,
    indent: int = 2,
    app: Any | None = None,
) -> tuple[bool, str]:
    """Extract and write OpenAPI JSON, returning (matches_existing, serialized)."""
    resolved_app = load_app(target) if app is None else app
    schema = extract_openapi_schema(resolved_app)
    rendered = serialize_openapi(schema, indent=indent)

    if out_path is None:
        return True, rendered
    if check:
        existing = out_path.read_text(encoding="utf-8") if out_path.is_file() else None
        return existing == rendered, rendered

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rendered, encoding="utf-8")
    return True, rendered


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Dump FastAPI OpenAPI JSON schema for docs and client generation."
    )
    parser.add_argument(
        "--target",
        default=DEFAULT_TARGET,
        help=f"ASGI app or factory in module:attr form (default: {DEFAULT_TARGET}).",
    )
    parser.add_argument(
        "--out",
        default=str(DEFAULT_OUT),
        help=f"Output file path, or '-' for stdout (default: {DEFAULT_OUT}).",
    )
    parser.add_argument(
        "--indent",
        type=int,
        default=2,
        help="JSON indentation level (default: 2).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check that --out matches generated schema without modifying disk.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for OpenAPI schema export and CI drift verification."""
    args = _build_parser().parse_args(list(argv) if argv is not None else None)
    _try_load_config_version()
    out_path = None if args.out == "-" else Path(args.out)

    try:
        matches, rendered = dump_openapi(
            target=args.target,
            out_path=out_path,
            check=args.check,
            indent=args.indent,
        )
    except Exception as exc:
        print(f"error: failed to export OpenAPI schema: {exc}", file=sys.stderr)
        return 1

    if out_path is None:
        sys.stdout.write(rendered)
        return 0
    if args.check and not matches:
        print(
            f"OpenAPI drift at {out_path}; run scripts/gen_openapi.py to update.",
            file=sys.stderr,
        )
        return 1
    action = "matches" if args.check else "wrote"
    print(f"{action} {out_path} ({len(rendered.encode('utf-8'))} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
