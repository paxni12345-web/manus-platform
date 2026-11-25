---
name: resume-builder
description: "Resume Builder: สร้าง/ปรับเรซูเม่ตามตำแหน่ง (ไทย/อังกฤษ) พร้อม ATS check"
version: "1.0.0"
triggers: ["resume-builder", "resume builder", "writing_life", "สร้าง", "ปรับเรซูเม่ตามตำแหน่ง", "ไทย"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Resume Builder

Purpose: สร้าง/ปรับเรซูเม่ตามตำแหน่ง (ไทย/อังกฤษ) พร้อม ATS check

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `resume-builder`.
