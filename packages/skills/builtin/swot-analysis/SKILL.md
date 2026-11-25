---
name: swot-analysis
description: "Swot Analysis: SWOT จากข้อมูลจริง — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["swot-analysis", "swot analysis", "writing_life", "SWOT", "จากข้อมูลจริง"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Swot Analysis

Purpose: SWOT จากข้อมูลจริง

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `swot-analysis`.
