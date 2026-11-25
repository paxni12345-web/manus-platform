---
name: email-to-task
description: "Email To Task: แปลงอีเมลเป็นงาน — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["email-to-task", "email to task", "writing_life", "แปลงอีเมลเป็นงาน"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Email To Task

Purpose: แปลงอีเมลเป็นงาน

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `email-to-task`.
