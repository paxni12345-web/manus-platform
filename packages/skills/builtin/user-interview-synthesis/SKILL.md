---
name: user-interview-synthesis
description: "User Interview Synthesis: สังเคราะห์บทสัมภาษณ์เป็น insight"
version: "1.0.0"
triggers: ["user-interview-synthesis", "user interview synthesis", "ops_finance", "สังเคราะห์บทสัมภาษณ์เป็น", "insight"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# User Interview Synthesis

Purpose: สังเคราะห์บทสัมภาษณ์เป็น insight

## Workflow Checklist
1. Reconcile subtotals, tax, currency, and rounding precision.
2. Highlight key risks, owners, milestones, and thresholds.
3. Treat projections as models rather than audited financials.
4. Require explicit approval before sending external documents.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `user-interview-synthesis`.
