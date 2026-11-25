---
name: nda-draft
description: "Nda Draft: ร่าง NDA จากเทมเพลต + ตัวแปรคู่สัญญา"
version: "1.0.0"
triggers: ["nda-draft", "nda draft", "writing_life", "ร่าง", "NDA", "จากเทมเพลต"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Nda Draft

Purpose: ร่าง NDA จากเทมเพลต + ตัวแปรคู่สัญญา

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `nda-draft`.
