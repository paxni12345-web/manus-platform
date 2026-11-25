---
name: project-plan-gantt
description: "Project Plan Gantt: แผนโครงการ + Gantt (xlsx)"
version: "1.0.0"
triggers: ["project-plan-gantt", "project plan gantt", "ops_finance", "แผนโครงการ", "Gantt", "xlsx"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Project Plan Gantt

Purpose: แผนโครงการ + Gantt (xlsx)

## Workflow Checklist
1. Reconcile subtotals, tax, currency, and rounding precision.
2. Highlight key risks, owners, milestones, and thresholds.
3. Treat projections as models rather than audited financials.
4. Require explicit approval before sending external documents.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `project-plan-gantt`.
