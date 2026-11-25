---
name: contract-review
description: "Contract Review: ไล่อ่านสัญญา ชี้ข้อเสี่ยง (ไม่ใช่คำปรึกษากฎหมาย)"
version: "1.0.0"
triggers: ["contract-review", "contract review", "writing_life", "ไล่อ่านสัญญา", "ชี้ข้อเสี่ยง", "ไม่ใช่คำปรึกษากฎหมาย"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Contract Review

Purpose: ไล่อ่านสัญญา ชี้ข้อเสี่ยง (ไม่ใช่คำปรึกษากฎหมาย)

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `contract-review`.
