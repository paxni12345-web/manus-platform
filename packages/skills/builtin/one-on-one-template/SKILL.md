---
name: one-on-one-template
description: "One On One Template: แม่แบบ 1:1 — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["one-on-one-template", "one on one template", "writing_life", "แม่แบบ"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# One On One Template

Purpose: แม่แบบ 1:1

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `one-on-one-template`.
