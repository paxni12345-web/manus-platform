---
name: pptx
description: Design presentation decks (.pptx) with one key message per slide, readable contrast, and visual preview checks.
version: 1.0.0
triggers: [pptx, powerpoint, slides, deck, สไลด์, งานนำเสนอ]
permissions:
  tools: [pptx_create, shell_exec]
---

# PPTX Presentation Skill

1. Keep **one key takeaway per slide**; limit body text to concise bullets (max 5–6 lines).
2. Enforce minimum font sizes (titles >= 24pt, body >= 14pt) and high foreground/background contrast.
3. Embed `Noto Sans Thai` / `Sarabun` for Thai slides to prevent missing-glyph boxes.
4. Render slide previews via `scripts/render_preview.py <deck.pptx> <out_dir>` and inspect for text overflow before delivery.
