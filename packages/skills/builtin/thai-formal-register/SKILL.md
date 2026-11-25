---
name: thai-formal-register
description: "Thai Formal Register: ปรับระดับภาษาไทย (ทางการ/กึ่งทางการ/กันเอง/ราชาศัพท์)"
version: "1.0.0"
triggers: ["thai-formal-register", "thai formal register", "thai", "ปรับระดับภาษาไทย", "ทางการ", "กึ่งทางการ"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Thai Formal Register

Purpose: ปรับระดับภาษาไทย (ทางการ/กึ่งทางการ/กันเอง/ราชาศัพท์)

## Workflow Checklist
1. Normalize Thai vowels/tone marks and strip zero-width chars.
2. Convert Buddhist Era (BE = CE + 543) dates explicitly.
3. Attach clear non-legal/non-tax disclaimer on regulatory guides.
4. Mask raw 13-digit Thai National IDs in logs and summaries.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `thai-formal-register`.
