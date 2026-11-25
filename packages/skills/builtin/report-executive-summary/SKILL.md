---
name: report-executive-summary
description: "Report Executive Summary: สรุปผู้บริหารจากรายงานยาว"
version: "1.0.0"
triggers: ["report-executive-summary", "report executive summary", "writing_life", "สรุปผู้บริหารจากรายงานยาว"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Report Executive Summary

Purpose: สรุปผู้บริหารจากรายงานยาว

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `report-executive-summary`.
