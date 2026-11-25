---
name: sop-writer
description: "Sop Writer: เขียน SOP ทีละขั้นพร้อมจุดตรวจ"
version: "1.0.0"
triggers: ["sop-writer", "sop writer", "writing_life", "เขียน", "SOP", "ทีละขั้นพร้อมจุดตรวจ"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Sop Writer

Purpose: เขียน SOP ทีละขั้นพร้อมจุดตรวจ

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `sop-writer`.
