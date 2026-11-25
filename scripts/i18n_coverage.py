"""Report i18n catalog key coverage, missing keys, and placeholder mismatches.

Rank-6 script: standalone stdlib + PyYAML only; never imports evals or apps.web.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

_PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)(?:,[^}]*)?\}")


@dataclass(frozen=True, slots=True)
class LocaleCoverageReport:
    """Coverage and parity metrics for a single locale catalog."""

    locale: str
    total_keys: int
    present_keys: int
    coverage_pct: float
    missing_keys: list[str] = field(default_factory=list)
    extra_keys: list[str] = field(default_factory=list)
    placeholder_mismatches: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Return True when no keys are missing and all placeholders match."""
        return not self.missing_keys and not self.placeholder_mismatches


def flatten_catalog(node: dict[str, Any], prefix: str = "") -> dict[str, str]:
    """Flatten nested JSON/YAML message dicts into dot-separated key -> string."""
    out: dict[str, str] = {}
    for key, value in node.items():
        full_key = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(value, dict):
            out.update(flatten_catalog(value, full_key))
        elif isinstance(value, str):
            out[full_key] = value
        elif value is not None:
            out[full_key] = str(value)
    return out


def extract_placeholders(template: str) -> tuple[str, ...]:
    """Return sorted unique placeholder names from `{var}` tokens."""
    return tuple(sorted(set(_PLACEHOLDER_RE.findall(template))))


def load_catalog(path: Path) -> dict[str, str]:
    """Load a `.json`, `.yaml`, or `.yml` translation catalog file."""
    raw_text = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    if suffix == ".json":
        parsed = json.loads(raw_text)
    elif suffix in {".yaml", ".yml"}:
        parsed = yaml.safe_load(raw_text)
    else:
        raise ValueError(f"Unsupported catalog extension: {path.suffix}")
    if not isinstance(parsed, dict):
        raise ValueError(f"Catalog {path} must be a mapping at root")
    return flatten_catalog(parsed)


def compare_catalog(
    locale: str,
    reference: dict[str, str],
    target: dict[str, str],
) -> LocaleCoverageReport:
    """Compare a target locale catalog against the reference catalog."""
    missing_keys: list[str] = []
    placeholder_mismatches: list[str] = []

    for key, ref_val in sorted(reference.items()):
        tgt_val = target.get(key)
        if tgt_val is None:
            missing_keys.append(key)
            continue
        if extract_placeholders(ref_val) != extract_placeholders(tgt_val):
            placeholder_mismatches.append(key)

    extra_keys = sorted(k for k in target if k not in reference)
    total = len(reference)
    present = total - len(missing_keys)
    pct = 100.0 if total == 0 else round((present / total) * 100.0, 2)

    return LocaleCoverageReport(
        locale=locale,
        total_keys=total,
        present_keys=present,
        coverage_pct=pct,
        missing_keys=missing_keys,
        extra_keys=extra_keys,
        placeholder_mismatches=placeholder_mismatches,
    )


def check_catalogs_dir(
    catalogs_dir: Path,
    *,
    reference_locale: str = "en",
) -> list[LocaleCoverageReport]:
    """Scan a directory of `<locale>.{json,yaml,yml}` files against reference."""
    files = sorted(
        p
        for p in catalogs_dir.iterdir()
        if p.is_file() and p.suffix.lower() in {".json", ".yaml", ".yml"}
    )
    catalogs: dict[str, dict[str, str]] = {p.stem: load_catalog(p) for p in files}
    if reference_locale not in catalogs:
        raise FileNotFoundError(
            f"Reference locale {reference_locale!r} not found in {catalogs_dir}"
        )
    ref = catalogs[reference_locale]
    return [
        compare_catalog(locale, ref, data)
        for locale, data in sorted(catalogs.items())
        if locale != reference_locale
    ]


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for i18n coverage checks."""
    parser = argparse.ArgumentParser(description="Check i18n catalog coverage.")
    parser.add_argument(
        "--catalogs-dir",
        type=Path,
        default=Path("apps/web/src/i18n/messages"),
        help="Directory containing <locale>.json or <locale>.yaml files.",
    )
    parser.add_argument("--ref", default="en", help="Reference locale stem.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    args = parser.parse_args(argv)

    reports = check_catalogs_dir(args.catalogs_dir, reference_locale=args.ref)
    if args.json:
        payload = [
            {
                "locale": r.locale,
                "coverage_pct": r.coverage_pct,
                "missing_keys": r.missing_keys,
                "extra_keys": r.extra_keys,
                "placeholder_mismatches": r.placeholder_mismatches,
                "ok": r.ok,
            }
            for r in reports
        ]
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        for r in reports:
            status = "OK" if r.ok else "FAIL"
            print(
                f"[{status}] {r.locale}: {r.present_keys}/{r.total_keys} "
                f"({r.coverage_pct}%) missing={len(r.missing_keys)} "
                f"placeholders={len(r.placeholder_mismatches)}"
            )

    return 0 if all(r.ok for r in reports) else 1


if __name__ == "__main__":
    sys.exit(main())
