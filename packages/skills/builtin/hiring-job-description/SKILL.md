---
name: hiring-job-description
description: "Hiring Job Description: ประกาศรับสมัคร"
version: "1.0.0"
triggers: ["hiring-job-description", "hiring job description", "ops_finance", "ประกาศรับสมัคร"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Hiring Job Description

Purpose: ประกาศรับสมัคร

## Workflow Checklist
1. Reconcile subtotals, tax, currency, and rounding precision.
2. Highlight key risks, owners, milestones, and thresholds.
3. Treat projections as models rather than audited financials.
4. Require explicit approval before sending external documents.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `hiring-job-description`.
