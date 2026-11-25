---
name: thai-date-buddhist-era
description: "Thai Date Buddhist Era: แปลงวันที่ พ.ศ./ค.ศ."
version: "1.0.0"
triggers: ["thai-date-buddhist-era", "thai date buddhist era", "thai", "แปลงวันที่"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Thai Date Buddhist Era

Purpose: แปลงวันที่ พ.ศ./ค.ศ.

## Workflow Checklist
1. Normalize Thai vowels/tone marks and strip zero-width chars.
2. Convert Buddhist Era (BE = CE + 543) dates explicitly.
3. Attach clear non-legal/non-tax disclaimer on regulatory guides.
4. Mask raw 13-digit Thai National IDs in logs and summaries.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `thai-date-buddhist-era`.
