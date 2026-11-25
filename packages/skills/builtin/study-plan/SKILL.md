---
name: study-plan
description: "Study Plan: แผนอ่านหนังสือ — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["study-plan", "study plan", "writing_life", "แผนอ่านหนังสือ"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Study Plan

Purpose: แผนอ่านหนังสือ

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `study-plan`.
