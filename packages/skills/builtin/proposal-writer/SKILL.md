---
name: proposal-writer
description: "Proposal Writer: ข้อเสนอโครงการ/บริการ"
version: "1.0.0"
triggers: ["proposal-writer", "proposal writer", "writing_life", "ข้อเสนอโครงการ", "บริการ"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Proposal Writer

Purpose: ข้อเสนอโครงการ/บริการ

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `proposal-writer`.
