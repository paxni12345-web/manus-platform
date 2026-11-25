---
name: thai-employment-docs
description: "Thai Employment Docs: เอกสารจ้างงานพื้นฐาน"
version: "1.0.0"
triggers: ["thai-employment-docs", "thai employment docs", "thai", "เอกสารจ้างงานพื้นฐาน"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Thai Employment Docs

Purpose: เอกสารจ้างงานพื้นฐาน

## Workflow Checklist
1. Normalize Thai vowels/tone marks and strip zero-width chars.
2. Convert Buddhist Era (BE = CE + 543) dates explicitly.
3. Attach clear non-legal/non-tax disclaimer on regulatory guides.
4. Mask raw 13-digit Thai National IDs in logs and summaries.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `thai-employment-docs`.
