---
name: kpi-dashboard-spec
description: "Kpi Dashboard Spec: สเปกแดชบอร์ด KPI"
version: "1.0.0"
triggers: ["kpi-dashboard-spec", "kpi dashboard spec", "data", "สเปกแดชบอร์ด", "KPI"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Kpi Dashboard Spec

Purpose: สเปกแดชบอร์ด KPI

## Workflow Checklist
1. Profile row counts, nulls, duplicates, and inferred column types.
2. Keep transforms deterministic and reversible with an audit note.
3. State statistical assumptions and sample-size caveats clearly.
4. Validate schema compatibility before downstream export.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `kpi-dashboard-spec`.
