---
name: thai-vat-invoice
description: "Thai Vat Invoice: ใบกำกับภาษีที่มีองค์ประกอบครบ"
version: "1.0.0"
triggers: ["thai-vat-invoice", "thai vat invoice", "thai", "ใบกำกับภาษีที่มีองค์ประกอบครบ"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Thai Vat Invoice

Purpose: ใบกำกับภาษีที่มีองค์ประกอบครบ

## Workflow Checklist
1. Normalize Thai vowels/tone marks and strip zero-width chars.
2. Convert Buddhist Era (BE = CE + 543) dates explicitly.
3. Attach clear non-legal/non-tax disclaimer on regulatory guides.
4. Mask raw 13-digit Thai National IDs in logs and summaries.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `thai-vat-invoice`.
