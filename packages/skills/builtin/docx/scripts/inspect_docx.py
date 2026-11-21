"""Inspect a .docx file's headings, tables, images, and word count as JSON.

Callers: Builtin docx skill and unit tests.
Constraints: Pure stdlib + zipfile/xml.etree; <= 280 LOC; mypy strict.
"""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

_W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def inspect_docx(path: Path) -> dict[str, Any]:
    """Extract structural summary (headings, tables, images, words) from a .docx."""
    if not path.is_file():
        raise FileNotFoundError(f"DOCX file not found: {path}")

    headings: list[dict[str, str]] = []
    word_count = 0
    table_count = 0
    image_count = 0

    with zipfile.ZipFile(path, "r") as zf:
        names = zf.namelist()
        image_count = sum(1 for n in names if n.startswith("word/media/"))
        if "word/document.xml" not in names:
            raise ValueError("Invalid DOCX: missing word/document.xml")
        xml_bytes = zf.read("word/document.xml")

    root = ET.fromstring(xml_bytes)  # noqa: S314
    body = root.find(f"{_W_NS}body")
    if body is not None:
        table_count = len(body.findall(f"{_W_NS}tbl"))
        for para in body.findall(f".//{_W_NS}p"):
            text = "".join(t.text or "" for t in para.findall(f".//{_W_NS}t")).strip()
            if not text:
                continue
            word_count += len(text.split())
            pstyle = para.find(f"{_W_NS}pPr/{_W_NS}pStyle")
            style_val = (
                pstyle.attrib.get(f"{_W_NS}val", "") if pstyle is not None else ""
            )
            if style_val.lower().startswith("heading"):
                headings.append({"style": style_val, "text": text})

    return {
        "file": str(path),
        "headings": headings,
        "heading_count": len(headings),
        "table_count": table_count,
        "image_count": image_count,
        "word_count": word_count,
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint printing JSON summary to stdout."""
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 1:
        print("Usage: inspect_docx.py <path.docx>", file=sys.stderr)
        return 2
    result = inspect_docx(Path(args[0]))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
