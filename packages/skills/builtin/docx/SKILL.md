---
name: docx
description: Create and inspect Word (.docx) documents with Thai typography, structured headings, and tables.
version: 1.0.0
triggers: [docx, word, document, เอกสาร word]
permissions:
  tools: [docx_create, file_read]
---

# DOCX Creation & Inspection Skill

1. Use `docx_create` or `packages/docgen/docx/` builders instead of raw XML edits.
2. Structure documents with clear H1/H2/H3 heading hierarchy, table of contents for > 5 pages, and styled tables.
3. For Thai text, configure `Noto Sans Thai` or `Sarabun` with proper line spacing (`1.15`–`1.3`).
4. Before delivering, run `scripts/inspect_docx.py <path.docx>` to verify heading count, tables, and non-empty body.
