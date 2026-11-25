---
name: meeting-minutes
description: "Meeting Minutes: สรุปประชุมเป็นรายงาน + action items + owner/due"
version: "1.0.0"
triggers: ["meeting-minutes", "meeting minutes", "writing_life", "สรุปประชุมเป็นรายงาน", "action", "items"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Meeting Minutes

Purpose: สรุปประชุมเป็นรายงาน + action items + owner/due

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `meeting-minutes`.
