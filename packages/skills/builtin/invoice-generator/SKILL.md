---
name: invoice-generator
description: "Invoice Generator: ใบแจ้งหนี้/ใบเสร็จจากข้อมูลลูกค้า (xlsx/pdf)"
version: "1.0.0"
triggers: ["invoice-generator", "invoice generator", "ops_finance", "ใบแจ้งหนี้", "ใบเสร็จจากข้อมูลลูกค้า", "xlsx"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Invoice Generator

Purpose: ใบแจ้งหนี้/ใบเสร็จจากข้อมูลลูกค้า (xlsx/pdf)

## Workflow Checklist
1. Reconcile subtotals, tax, currency, and rounding precision.
2. Highlight key risks, owners, milestones, and thresholds.
3. Treat projections as models rather than audited financials.
4. Require explicit approval before sending external documents.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `invoice-generator`.
