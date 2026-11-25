---
name: unit-economics
description: "Unit Economics: unit economics (CAC/LTV)"
version: "1.0.0"
triggers: ["unit-economics", "unit economics", "ops_finance", "unit", "economics", "CAC"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Unit Economics

Purpose: unit economics (CAC/LTV)

## Workflow Checklist
1. Reconcile subtotals, tax, currency, and rounding precision.
2. Highlight key risks, owners, milestones, and thresholds.
3. Treat projections as models rather than audited financials.
4. Require explicit approval before sending external documents.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `unit-economics`.
