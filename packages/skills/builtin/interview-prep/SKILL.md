---
name: interview-prep
description: "Interview Prep: เตรียมสัมภาษณ์งาน — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["interview-prep", "interview prep", "ops_finance", "เตรียมสัมภาษณ์งาน"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Interview Prep

Purpose: เตรียมสัมภาษณ์งาน

## Workflow Checklist
1. Reconcile subtotals, tax, currency, and rounding precision.
2. Highlight key risks, owners, milestones, and thresholds.
3. Treat projections as models rather than audited financials.
4. Require explicit approval before sending external documents.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `interview-prep`.
