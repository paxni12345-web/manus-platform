"""DOCX headers, footers, and dynamic Word PAGE/NUMPAGES fields.

Callers: docgen/docx/builder.py.
Constraints: Inserts w:fldSimple PAGE fields into section footers.
"""

from __future__ import annotations

from docx.document import Document as DocxDocument
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


def _append_field(paragraph: object, field_name: str) -> None:
    p_el = getattr(paragraph, "_p", None)
    if p_el is None:
        return
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), f" {field_name} ")
    p_el.append(fld)


def apply_headers_footers(
    doc: DocxDocument,
    *,
    header_text: str = "",
    footer_text: str = "",
    page_numbers: bool = True,
) -> None:
    """Apply header text, footer text, and PAGE number field to all sections."""
    for section in doc.sections:
        if header_text:
            hp = section.header.paragraphs[0]
            hp.text = header_text
        if footer_text or page_numbers:
            fp = section.footer.paragraphs[0]
            fp.text = f"{footer_text}  " if footer_text else ""
            if page_numbers:
                fp.add_run("Page ")
                _append_field(fp, "PAGE")
                fp.add_run(" of ")
                _append_field(fp, "NUMPAGES")
