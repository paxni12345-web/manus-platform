"""Verify resource and model parity across all SDK language packages."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_PACKAGES_DIR = Path("packages")

SDK_DIR_TO_LANG: dict[str, str] = {
    "sdk-python": "python",
    "sdk-ts": "ts",
    "sdk-go": "go",
    "sdk-rust": "rust",
    "sdk-java": "java",
    "sdk-kotlin": "kotlin",
    "sdk-swift": "swift",
    "sdk-dotnet": "csharp",
    "sdk-php": "php",
    "sdk-ruby": "ruby",
}

DEFAULT_RESOURCES: tuple[str, ...] = (
    "tasks",
    "files",
    "events",
    "extensions",
    "org",
    "schedules",
)


class ParityError(RuntimeError):
    """Raised when one or more SDK languages are missing required resources."""


@dataclass(frozen=True)
class ParityReport:
    """Parity verification result across SDK packages."""

    checked_languages: tuple[str, ...]
    missing_by_language: dict[str, tuple[str, ...]] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        """Return True if no language is missing any required resource."""
        return not any(self.missing_by_language.values())


def _collect_sdk_tokens(sdk_dir: Path) -> set[str]:
    tokens: set[str] = set()
    if not sdk_dir.is_dir():
        return tokens
    for path in sdk_dir.rglob("*"):
        if not path.is_file():
            continue
        if any(part.startswith(".") or part == "__pycache__" for part in path.parts):
            continue
        stem = path.stem.lower()
        tokens.add(stem)
        for suffix in ("api", "_api"):
            if stem.endswith(suffix):
                tokens.add(stem[: -len(suffix)])
        if path.suffix in {".py", ".ts"} and stem in {"client", "async_client"}:
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            for res in DEFAULT_RESOURCES:
                if res in text:
                    tokens.add(res)
    return tokens


def check_parity(
    packages_dir: Path = DEFAULT_PACKAGES_DIR,
    *,
    required_resources: Sequence[str] = DEFAULT_RESOURCES,
    languages: Sequence[str] | None = None,
) -> ParityReport:
    """Inspect packages/sdk-* directories and report missing resources per language."""
    missing: dict[str, tuple[str, ...]] = {}
    checked: list[str] = []
    target_langs = set(languages) if languages else None

    for dir_name, lang in sorted(SDK_DIR_TO_LANG.items()):
        if target_langs is not None and lang not in target_langs:
            continue
        sdk_dir = packages_dir / dir_name
        if not sdk_dir.is_dir():
            checked.append(lang)
            missing[lang] = tuple(required_resources)
            continue
        checked.append(lang)
        tokens = _collect_sdk_tokens(sdk_dir)
        lang_missing = tuple(r for r in required_resources if r.lower() not in tokens)
        if lang_missing:
            missing[lang] = lang_missing

    return ParityReport(checked_languages=tuple(checked), missing_by_language=missing)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check resource parity across all SDK packages."
    )
    parser.add_argument(
        "--packages-dir",
        default=str(DEFAULT_PACKAGES_DIR),
        help="Path to packages directory.",
    )
    parser.add_argument(
        "--resource",
        action="append",
        default=None,
        help="Required resource name (repeatable).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for SDK parity verification."""
    args = _build_parser().parse_args(list(argv) if argv is not None else None)
    resources = tuple(args.resource) if args.resource else DEFAULT_RESOURCES
    report = check_parity(Path(args.packages_dir), required_resources=resources)
    if not report.ok:
        for lang, missing in sorted(report.missing_by_language.items()):
            print(
                f"PARITY FAIL [{lang}]: missing {', '.join(missing)}", file=sys.stderr
            )
        return 1
    print(f"PARITY OK across {len(report.checked_languages)} SDK languages.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
