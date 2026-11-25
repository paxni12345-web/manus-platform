"""Runtime checklist helper for builtin skill."""

from __future__ import annotations

import json
import re
import sys
from typing import Any

SKILL_NAME = "csv-cleaning"
SKILL_CATEGORY = "data"
SKILL_SUMMARY = "ล้างข้อมูล CSV (ซ้ำ ว่าง ชนิดข้อมูล) พร้อมรายงานการเปลี่ยนแปลง"
CHECKLIST: tuple[str, ...] = (
    "Profile row counts, nulls, duplicates, and inferred column types.",
    "Keep transforms deterministic and reversible with an audit note.",
    "State statistical assumptions and sample-size caveats clearly.",
    "Validate schema compatibility before downstream export.",
)
_THAI_ID_RE = re.compile(r"(?<!\d)\d{13}(?!\d)")


def _redact_sensitive(text: str) -> str:
    return _THAI_ID_RE.sub("[REDACTED_ID]", text)


def run(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Validate payload fields and return structured workflow steps."""
    data = dict(payload or {})
    raw_input = str(data.get("input", data.get("text", "")))
    sanitized_preview = _redact_sensitive(raw_input[:240])
    mode = str(data.get("mode", "standard"))
    items = data.get("items")
    item_count = len(items) if isinstance(items, list) else (1 if raw_input else 0)

    warnings: list[str] = []
    if _THAI_ID_RE.search(raw_input):
        warnings.append("Detected 13-digit identifier; masked in preview.")
    if SKILL_CATEGORY == "thai" and "legal" in SKILL_SUMMARY.lower():
        warnings.append("Informational output only; verify against official guidance.")

    return {
        "ok": True,
        "skill": SKILL_NAME,
        "category": SKILL_CATEGORY,
        "mode": mode,
        "item_count": item_count,
        "preview": sanitized_preview,
        "checklist": list(CHECKLIST),
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint reading optional JSON argument and printing report."""
    args = argv if argv is not None else sys.argv[1:]
    payload: dict[str, Any] = {}
    if args:
        parsed = json.loads(args[0])
        if isinstance(parsed, dict):
            payload = parsed
    print(json.dumps(run(payload), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
