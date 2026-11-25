---
name: jingle-brief
description: "Jingle Brief: บรีฟเพลงโฆษณาต้นฉบับ — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["jingle-brief", "jingle brief", "writing_life", "บรีฟเพลงโฆษณาต้นฉบับ"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Jingle Brief

Purpose: บรีฟเพลงโฆษณาต้นฉบับ

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `jingle-brief`.
