---
name: pdf
description: Generate and verify PDF documents with Thai glyph shaping, clean tables, pagination, and citations.
version: 1.0.0
triggers: [pdf, report, เอกสาร pdf]
permissions:
  tools: [pdf_create, file_read]
---

# PDF Document Skill

1. Use `pdf_create` with embedded `Noto Sans Thai` / `Sarabun` fonts so Thai vowels and tone marks shape cleanly.
2. Avoid splitting table headers or short callout boxes awkwardly across page breaks.
3. Include page numbers, generation date, and explicit source citations for factual claims.
4. Run `scripts/check_thai_glyphs.py <file.pdf>` to verify no replacement glyphs or missing Thai font encodings exist.
