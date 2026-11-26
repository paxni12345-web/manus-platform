"""JSONL dataset exporter."""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any


def export_jsonl(
    rows: Iterable[dict[str, Any]],
    *,
    output_path: Path | None = None,
) -> str:
    """Serialize rows as newline-delimited JSON and optionally write to disk."""
    lines = [
        json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        for row in rows
    ]
    content = "\n".join(lines) + ("\n" if lines else "")
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(content, encoding="utf-8")
    return content
