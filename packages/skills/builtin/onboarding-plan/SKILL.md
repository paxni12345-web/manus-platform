---
name: onboarding-plan
description: "Onboarding Plan: แผนปฐมนิเทศ 30-60-90"
version: "1.0.0"
triggers: ["onboarding-plan", "onboarding plan", "ops_finance", "แผนปฐมนิเทศ", "30", "60"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Onboarding Plan

Purpose: แผนปฐมนิเทศ 30-60-90

## Workflow Checklist
1. Reconcile subtotals, tax, currency, and rounding precision.
2. Highlight key risks, owners, milestones, and thresholds.
3. Treat projections as models rather than audited financials.
4. Require explicit approval before sending external documents.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `onboarding-plan`.
