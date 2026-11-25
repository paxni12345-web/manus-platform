---
name: rfp-response
description: "Rfp Response: ตอบ RFP แบบ checklist — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["rfp-response", "rfp response", "writing_life", "ตอบ", "RFP", "แบบ"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Rfp Response

Purpose: ตอบ RFP แบบ checklist

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `rfp-response`.
