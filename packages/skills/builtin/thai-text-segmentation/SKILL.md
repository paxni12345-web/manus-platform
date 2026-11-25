---
name: thai-text-segmentation
description: "Thai Text Segmentation: ตัดคำไทย — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["thai-text-segmentation", "thai text segmentation", "thai", "ตัดคำไทย"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Thai Text Segmentation

Purpose: ตัดคำไทย

## Workflow Checklist
1. Normalize Thai vowels/tone marks and strip zero-width chars.
2. Convert Buddhist Era (BE = CE + 543) dates explicitly.
3. Attach clear non-legal/non-tax disclaimer on regulatory guides.
4. Mask raw 13-digit Thai National IDs in logs and summaries.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `thai-text-segmentation`.
