---
name: procurement-checklist
description: "Procurement Checklist: เช็กลิสต์จัดซื้อ"
version: "1.0.0"
triggers: ["procurement-checklist", "procurement checklist", "ops_finance", "เช็กลิสต์จัดซื้อ"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Procurement Checklist

Purpose: เช็กลิสต์จัดซื้อ

## Workflow Checklist
1. Reconcile subtotals, tax, currency, and rounding precision.
2. Highlight key risks, owners, milestones, and thresholds.
3. Treat projections as models rather than audited financials.
4. Require explicit approval before sending external documents.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `procurement-checklist`.
