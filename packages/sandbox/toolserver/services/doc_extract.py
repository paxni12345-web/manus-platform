"""Document text and structure extractor for PDF, DOCX, XLSX, PPTX, and CSV.

Callers: Toolserver files router and sandbox document tests.
Constraints: Pure stdlib fallback for Office/CSV/text; optional pypdf/docx/openpyxl.
"""

from __future__ import annotations

import csv
import importlib
import io
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

from packages.contracts.sandbox import ResourceLimits


@dataclass(frozen=True, slots=True)
class ExtractedDocument:
    """Extracted document content paired with format and page/sheet count."""

    path: str
    format: str
    text: str
    pages_or_sheets: int
    truncated: bool


def _extract_pdf(path: Path) -> tuple[str, int]:
    try:
        pypdf = importlib.import_module("pypdf")
    except ImportError as exc:
        raise RuntimeError("pypdf is required to extract PDF documents") from exc
    reader = pypdf.PdfReader(str(path))
    pages = [page.extract_text() or "" for page in reader.pages]
    body = "\n\n".join(f"--- Page {i} ---\n{txt}" for i, txt in enumerate(pages, 1))
    return body, len(pages)


def _extract_docx(path: Path) -> tuple[str, int]:
    try:
        docx_mod = importlib.import_module("docx")
    except ImportError:
        with zipfile.ZipFile(path) as zf:
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)  # noqa: S314
        paras = ["".join(p.itertext()) for p in root.iter() if p.tag.endswith("}p")]
        return "\n".join(line for line in paras if line.strip()), 1
    doc = docx_mod.Document(str(path))
    paras = [p.text for p in doc.paragraphs if p.text.strip()]
    return "\n".join(paras), 1


def _extract_xlsx(path: Path) -> tuple[str, int]:
    try:
        openpyxl = importlib.import_module("openpyxl")
    except ImportError:
        with zipfile.ZipFile(path) as zf:
            sheets = sorted(
                n
                for n in zf.namelist()
                if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")
            )
            shared: list[str] = []
            if "xl/sharedStrings.xml" in zf.namelist():
                sroot = ET.fromstring(zf.read("xl/sharedStrings.xml"))  # noqa: S314
                shared = [
                    "".join(si.itertext())
                    for si in sroot.iter()
                    if si.tag.endswith("}si")
                ]
            out: list[str] = []
            for idx, sheet_name in enumerate(sheets, 1):
                root = ET.fromstring(zf.read(sheet_name))  # noqa: S314
                rows: list[str] = []
                for row in root.iter():
                    if not row.tag.endswith("}row"):
                        continue
                    vals: list[str] = []
                    for cell in row:
                        ctype = cell.attrib.get("t")
                        val_node = next((c for c in cell if c.tag.endswith("}v")), None)
                        if val_node is None or val_node.text is None:
                            vals.append("")
                        elif ctype == "s" and val_node.text.isdigit():
                            vals.append(shared[int(val_node.text)])
                        else:
                            vals.append(val_node.text)
                    rows.append(" | ".join(vals))
                out.append(f"## Sheet {idx}\n" + "\n".join(rows))
        return "\n\n".join(out), len(sheets)

    wb = openpyxl.load_workbook(filename=str(path), read_only=True, data_only=True)
    sections: list[str] = []
    for title in wb.sheetnames:
        ws = wb[title]
        lines = [
            " | ".join("" if c is None else str(c) for c in row)
            for row in ws.iter_rows(values_only=True)
        ]
        sections.append(f"## {title}\n" + "\n".join(lines))
    wb.close()
    return "\n\n".join(sections), len(wb.sheetnames)


def _extract_pptx(path: Path) -> tuple[str, int]:
    with zipfile.ZipFile(path) as zf:
        slides = sorted(
            n
            for n in zf.namelist()
            if n.startswith("ppt/slides/slide") and n.endswith(".xml")
        )
        rendered: list[str] = []
        for idx, name in enumerate(slides, 1):
            root = ET.fromstring(zf.read(name))  # noqa: S314
            texts = [
                node.text
                for node in root.iter()
                if node.tag.endswith("}t") and node.text
            ]
            rendered.append(f"## Slide {idx}\n" + "\n".join(texts))
    return "\n\n".join(rendered), len(slides)


def _extract_csv(path: Path) -> tuple[str, int]:
    text = path.read_text(encoding="utf-8", errors="replace")
    rows = list(csv.reader(io.StringIO(text)))
    lines = [" | ".join(cell.strip() for cell in row) for row in rows]
    return "\n".join(lines), 1


def extract_document(
    path: Path, max_chars: int = 100_000, workspace_root: Path | None = None
) -> ExtractedDocument:
    """Extract readable text/markdown from pdf, docx, xlsx, pptx, csv, or text files."""
    resolved = path.resolve(strict=False)
    if workspace_root is not None:
        root = workspace_root.resolve(strict=False)
        if resolved != root and root not in resolved.parents:
            raise PermissionError(f"Document escapes workspace root: {path}")
    if not resolved.is_file():
        raise FileNotFoundError(str(path))
    _ = ResourceLimits()  # anchors contracts dependency cleanly
    ext = resolved.suffix.lower().lstrip(".")
    extractors = {
        "pdf": _extract_pdf,
        "docx": _extract_docx,
        "xlsx": _extract_xlsx,
        "pptx": _extract_pptx,
        "csv": _extract_csv,
    }
    if ext in extractors:
        text, count = extractors[ext](resolved)
    else:
        text = resolved.read_text(encoding="utf-8", errors="replace")
        count = 1
    truncated = len(text) > max_chars
    return ExtractedDocument(
        path=str(path),
        format=ext or "text",
        text=text[:max_chars] if truncated else text,
        pages_or_sheets=count,
        truncated=truncated,
    )


__all__ = ["ExtractedDocument", "extract_document"]
