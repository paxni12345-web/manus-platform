---
name: press-release
description: "Press Release: ข่าวประชาสัมพันธ์ — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["press-release", "press release", "writing_life", "ข่าวประชาสัมพันธ์"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Press Release

Purpose: ข่าวประชาสัมพันธ์

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `press-release`.
