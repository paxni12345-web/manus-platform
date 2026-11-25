---
name: calendar-to-brief
description: "Calendar To Brief: สรุปตารางวันเป็นบรีฟ"
version: "1.0.0"
triggers: ["calendar-to-brief", "calendar to brief", "writing_life", "สรุปตารางวันเป็นบรีฟ"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Calendar To Brief

Purpose: สรุปตารางวันเป็นบรีฟ

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `calendar-to-brief`.
