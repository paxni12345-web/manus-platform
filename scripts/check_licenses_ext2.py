"""Verify license compatibility for ext2 dependencies, images, fonts, and datasets.

Callers: CI security/license checks, developer CLI, and unit tests.
Constraints: Pure Python stdlib; <= 180 LOC; NEVER statically imports evals or apps.web.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

ALLOWED_LICENSES: Final[frozenset[str]] = frozenset(
    {
        "MIT",
        "APACHE-2.0",
        "BSD-2-CLAUSE",
        "BSD-3-CLAUSE",
        "ISC",
        "PSF-2.0",
        "MPL-2.0",
        "OFL-1.1",
        "CC-BY-4.0",
        "CC0-1.0",
        "UNLICENSE",
    }
)
DENIED_LICENSES: Final[frozenset[str]] = frozenset(
    {
        "GPL-2.0",
        "GPL-2.0-ONLY",
        "GPL-3.0",
        "GPL-3.0-ONLY",
        "AGPL-3.0",
        "AGPL-3.0-ONLY",
        "SSPL-1.0",
        "PROPRIETARY",
        "UNKNOWN",
    }
)


@dataclass(frozen=True, slots=True)
class LicenseItem:
    """Single dependency, image, font, or dataset license entry."""

    name: str
    kind: str
    license_id: str


@dataclass(frozen=True, slots=True)
class LicenseViolation:
    """Detected incompatible or disallowed license entry."""

    name: str
    kind: str
    license_id: str
    reason: str


@dataclass(frozen=True, slots=True)
class LicenseReport:
    """Aggregated license compliance report."""

    checked: int
    violations: tuple[LicenseViolation, ...]

    @property
    def ok(self) -> bool:
        """Return True when zero license violations were detected."""
        return len(self.violations) == 0


def check_licenses(
    items: Sequence[LicenseItem],
    *,
    allowed: frozenset[str] = ALLOWED_LICENSES,
    denied: frozenset[str] = DENIED_LICENSES,
) -> LicenseReport:
    """Validate license items against allowed and denied license sets."""
    violations: list[LicenseViolation] = []
    for item in items:
        norm = item.license_id.strip().upper()
        if not norm or norm in denied:
            violations.append(
                LicenseViolation(
                    name=item.name,
                    kind=item.kind,
                    license_id=item.license_id,
                    reason=f"denied license {norm or 'EMPTY'}",
                )
            )
        elif norm not in allowed:
            violations.append(
                LicenseViolation(
                    name=item.name,
                    kind=item.kind,
                    license_id=item.license_id,
                    reason=f"unapproved license {norm}",
                )
            )
    return LicenseReport(checked=len(items), violations=tuple(violations))


def load_license_items(input_path: Path) -> list[LicenseItem]:
    """Load license items from a JSON file ({items: [...]} or [...])."""
    raw: Any = json.loads(input_path.read_text(encoding="utf-8"))
    rows = raw.get("items", []) if isinstance(raw, dict) else raw
    return [
        LicenseItem(
            name=str(row.get("name", "")),
            kind=str(row.get("kind", "dependency")),
            license_id=str(row.get("license", row.get("license_id", "UNKNOWN"))),
        )
        for row in rows
        if isinstance(row, dict)
    ]


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for scripts/check_licenses_ext2.py."""
    parser = argparse.ArgumentParser(description="Check ext2 asset/dependency licenses")
    parser.add_argument("--input", type=Path, default=None)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(list(argv) if argv is not None else None)

    items = load_license_items(args.input) if args.input else []
    report = check_licenses(items)
    if args.as_json:
        print(
            json.dumps(
                {
                    "checked": report.checked,
                    "ok": report.ok,
                    "violations": [
                        {
                            "name": v.name,
                            "kind": v.kind,
                            "license": v.license_id,
                            "reason": v.reason,
                        }
                        for v in report.violations
                    ],
                },
                indent=2,
            )
        )
    else:
        print(f"Licenses checked={report.checked} violations={len(report.violations)}")
        for v in report.violations:
            print(
                f"VIOLATION [{v.kind}] {v.name}: {v.license_id} ({v.reason})",
                file=sys.stderr,
            )
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
