---
name: one-pager
description: "One Pager: เอกสารหน้าเดียวของผลิตภัณฑ์"
version: "1.0.0"
triggers: ["one-pager", "one pager", "writing_life", "เอกสารหน้าเดียวของผลิตภัณฑ์"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# One Pager

Purpose: เอกสารหน้าเดียวของผลิตภัณฑ์

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `one-pager`.
