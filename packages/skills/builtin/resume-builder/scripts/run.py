"""Runtime checklist helper for builtin skill."""

from __future__ import annotations

import json
import re
import sys
from typing import Any

SKILL_NAME = "resume-builder"
SKILL_CATEGORY = "writing_life"
SKILL_SUMMARY = "สร้าง/ปรับเรซูเม่ตามตำแหน่ง (ไทย/อังกฤษ) พร้อม ATS check"
CHECKLIST: tuple[str, ...] = (
    "Tailor tone, structure, and CTA to the target audience.",
    "Verify factual claims against user notes without invention.",
    "Deliver scannable headings, checklists, and clear next steps.",
    "Mask sensitive personal details in external templates.",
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
