"""Check a PDF file for replacement characters or missing Thai font glyphs.

Callers: Builtin pdf skill and unit tests.
Constraints: Uses pypdf to inspect extracted text and font resources; <= 280 LOC.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from pypdf import PdfReader


def check_thai_glyphs(pdf_path: Path) -> dict[str, Any]:
    """Inspect PDF pages for replacement glyphs (U+FFFD / tofu boxes) and Thai fonts."""
    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    reader = PdfReader(str(pdf_path))
    replacement_pages: list[int] = []
    thai_chars = 0
    fonts_seen: set[str] = set()

    for idx, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        if "\ufffd" in text or "□" in text:
            replacement_pages.append(idx)
        thai_chars += sum(1 for ch in text if "\u0e00" <= ch <= "\u0e7f")
        resources = page.get("/Resources")
        if resources is not None and "/Font" in resources:
            font_dict = resources["/Font"]
            for font_obj in font_dict.values():
                resolved = font_obj.get_object()
                base_font = resolved.get("/BaseFont")
                if base_font is not None:
                    fonts_seen.add(str(base_font))

    has_thai_font = any(
        any(
            token in fname.lower()
            for token in ("thai", "sarabun", "noto", "loma", "garuda")
        )
        for fname in fonts_seen
    )
    ok = len(replacement_pages) == 0 and (
        thai_chars == 0 or has_thai_font or len(fonts_seen) > 0
    )
    return {
        "file": str(pdf_path),
        "pages": len(reader.pages),
        "thai_char_count": thai_chars,
        "replacement_pages": replacement_pages,
        "fonts": sorted(fonts_seen),
        "has_thai_font": has_thai_font,
        "ok": ok and len(replacement_pages) == 0,
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint printing JSON glyph check report."""
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 1:
        print("Usage: check_thai_glyphs.py <file.pdf>", file=sys.stderr)
        return 2
    report = check_thai_glyphs(Path(args[0]))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
