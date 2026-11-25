---
name: deduplication
description: "Deduplication: จับข้อมูลซ้ำแบบ fuzzy"
version: "1.0.0"
triggers: ["deduplication", "deduplication", "data", "จับข้อมูลซ้ำแบบ", "fuzzy"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Deduplication

Purpose: จับข้อมูลซ้ำแบบ fuzzy

## Workflow Checklist
1. Profile row counts, nulls, duplicates, and inferred column types.
2. Keep transforms deterministic and reversible with an audit note.
3. State statistical assumptions and sample-size caveats clearly.
4. Validate schema compatibility before downstream export.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `deduplication`.
