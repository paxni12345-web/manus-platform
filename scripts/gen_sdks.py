"""Generate multi-language SDK artifacts and verify deterministic drift-free output."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from tools.sdkgen.events_union import DEFAULT_EVENT_VARIANTS, emit_events_union
from tools.sdkgen.model_emitter import emit_models
from tools.sdkgen.naming import SUPPORTED_LANGUAGES, normalize_lang
from tools.sdkgen.openapi_loader import load_openapi, normalize_spec
from tools.sdkgen.resource_emitter import emit_resources

DEFAULT_OUT_DIR = Path("generated/sdks")

_EXT_MAP: dict[str, str] = {
    "python": "py",
    "ts": "ts",
    "go": "go",
    "rust": "rs",
    "java": "java",
    "kotlin": "kt",
    "swift": "swift",
    "csharp": "cs",
    "php": "php",
    "ruby": "rb",
}


def render_sdk_files(
    spec_source: str | Path | Mapping[str, Any] = "apps.api.main:create_app",
    languages: Sequence[str] | None = None,
) -> dict[Path, str]:
    """Render deterministic relative paths -> file contents for selected SDKs."""
    raw = load_openapi(spec_source)
    norm = normalize_spec(raw)
    langs = (
        [normalize_lang(lang) for lang in languages]
        if languages
        else list(SUPPORTED_LANGUAGES)
    )

    files: dict[Path, str] = {}
    for lang in sorted(set(langs)):
        ext = _EXT_MAP[lang]
        files[Path(lang) / f"models.{ext}"] = emit_models(norm, lang)
        files[Path(lang) / f"events.{ext}"] = emit_events_union(
            DEFAULT_EVENT_VARIANTS, lang
        )
        for tag, content in emit_resources(norm, lang).items():
            files[Path(lang) / f"{tag}_api.{ext}"] = content
    return files


def sync_sdks(
    out_dir: Path = DEFAULT_OUT_DIR,
    *,
    spec_source: str | Path | Mapping[str, Any] = "apps.api.main:create_app",
    languages: Sequence[str] | None = None,
    check: bool = False,
) -> tuple[bool, list[Path]]:
    """Write generated SDK files or check for drift against disk when check=True."""
    rendered = render_sdk_files(spec_source=spec_source, languages=languages)
    drifted: list[Path] = []

    for rel_path, expected in rendered.items():
        target = out_dir / rel_path
        existing = target.read_text(encoding="utf-8") if target.is_file() else None
        if existing != expected:
            drifted.append(rel_path)
            if not check:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(expected, encoding="utf-8")

    return len(drifted) == 0, drifted


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate SDK models/resources/events from OpenAPI."
    )
    parser.add_argument(
        "--spec",
        default="apps.api.main:create_app",
        help="OpenAPI source (module:attr or file).",
    )
    parser.add_argument(
        "--out-dir",
        default=str(DEFAULT_OUT_DIR),
        help="Output directory for generated SDKs.",
    )
    parser.add_argument(
        "--lang",
        action="append",
        default=None,
        help="Target language (repeatable or comma-separated).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Fail without writing if generated files differ.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for SDK generation and drift checking."""
    args = _build_parser().parse_args(list(argv) if argv is not None else None)
    langs: list[str] | None = None
    if args.lang:
        langs = [
            part.strip()
            for item in args.lang
            for part in item.split(",")
            if part.strip()
        ]

    clean, drifted = sync_sdks(
        out_dir=Path(args.out_dir),
        spec_source=args.spec,
        languages=langs,
        check=args.check,
    )
    if args.check and not clean:
        joined = ", ".join(str(p) for p in drifted)
        print(
            f"SDK drift detected in {len(drifted)} file(s): {joined}",
            file=sys.stderr,
        )
        return 1
    mode = "verified" if args.check else "generated"
    print(f"SDKs {mode} ({len(drifted)} updated).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
