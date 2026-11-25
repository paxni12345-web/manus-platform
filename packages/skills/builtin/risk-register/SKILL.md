---
name: risk-register
description: "Risk Register: ทะเบียนความเสี่ยง — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["risk-register", "risk register", "ops_finance", "ทะเบียนความเสี่ยง"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Risk Register

Purpose: ทะเบียนความเสี่ยง

## Workflow Checklist
1. Reconcile subtotals, tax, currency, and rounding precision.
2. Highlight key risks, owners, milestones, and thresholds.
3. Treat projections as models rather than audited financials.
4. Require explicit approval before sending external documents.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `risk-register`.
