---
name: pdf-ocr-pipeline
description: "Pdf Ocr Pipeline: OCR PDF สแกน — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["pdf-ocr-pipeline", "pdf ocr pipeline", "media_design", "OCR", "PDF", "สแกน"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Pdf Ocr Pipeline

Purpose: OCR PDF สแกน

## Workflow Checklist
1. Preserve source aspect ratio, contrast, and readable type.
2. Output structured timelines and layout tokens cleanly.
3. Keep intermediate asset paths strictly inside task workspace.
4. Verify caption and alt-text accessibility requirements.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `pdf-ocr-pipeline`.
