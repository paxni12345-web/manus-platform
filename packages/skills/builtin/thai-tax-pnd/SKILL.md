---
name: thai-tax-pnd
description: "Thai Tax Pnd: แนวทางกรอก ภ.ง.ด. (ข้อมูลทั่วไป ไม่ใช่คำปรึกษาภาษี)"
version: "1.0.0"
triggers: ["thai-tax-pnd", "thai tax pnd", "thai", "แนวทางกรอก", "ข้อมูลทั่วไป", "ไม่ใช่คำปรึกษาภาษี"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Thai Tax Pnd

Purpose: แนวทางกรอก ภ.ง.ด. (ข้อมูลทั่วไป ไม่ใช่คำปรึกษาภาษี)

## Workflow Checklist
1. Normalize Thai vowels/tone marks and strip zero-width chars.
2. Convert Buddhist Era (BE = CE + 543) dates explicitly.
3. Attach clear non-legal/non-tax disclaimer on regulatory guides.
4. Mask raw 13-digit Thai National IDs in logs and summaries.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `thai-tax-pnd`.
