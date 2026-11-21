"""Automated Table of Contents (TOC) field and hierarchical heading numbering.

Callers: docgen/docx/builder.py.
Constraints: Inserts Word TOC XML field plus readable summary entries.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from docx.document import Document as DocxDocument
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


@dataclass(frozen=True, slots=True)
class TocEntry:
    """Single numbered heading entry in a Table of Contents."""

    level: int
    number: str
    title: str


def number_headings(headings: Sequence[tuple[int, str]]) -> list[TocEntry]:
    """Assign hierarchical section numbers (e.g. 1, 1.1, 1.1.1) to headings."""
    counters = [0, 0, 0, 0, 0, 0]
    entries: list[TocEntry] = []
    for level, title in headings:
        clamped = max(1, min(6, level))
        counters[clamped - 1] += 1
        for idx in range(clamped, len(counters)):
            counters[idx] = 0
        number = ".".join(str(counters[i]) for i in range(clamped))
        entries.append(TocEntry(level=clamped, number=number, title=title))
    return entries


def add_table_of_contents(
    doc: DocxDocument,
    entries: Sequence[TocEntry],
    *,
    title: str = "Table of Contents",
) -> None:
    """Insert a Word TOC field and fallback static outline entries."""
    doc.add_heading(title, level=1)

    p = doc.add_paragraph()
    run = p.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = 'TOC \\o "1-3" \\h \\z \\u'
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(fld_end)

    for entry in entries:
        indent = "  " * (entry.level - 1)
        doc.add_paragraph(f"{indent}{entry.number} {entry.title}")
