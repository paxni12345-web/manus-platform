---
name: customer-persona
description: "Customer Persona: สร้าง persona จากข้อมูลผู้ใช้"
version: "1.0.0"
triggers: ["customer-persona", "customer persona", "writing_life", "สร้าง", "persona", "จากข้อมูลผู้ใช้"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Customer Persona

Purpose: สร้าง persona จากข้อมูลผู้ใช้

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `customer-persona`.
