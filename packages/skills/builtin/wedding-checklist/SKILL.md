---
name: wedding-checklist
description: "Wedding Checklist: เช็กลิสต์งานแต่ง — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["wedding-checklist", "wedding checklist", "writing_life", "เช็กลิสต์งานแต่ง"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Wedding Checklist

Purpose: เช็กลิสต์งานแต่ง

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `wedding-checklist`.
