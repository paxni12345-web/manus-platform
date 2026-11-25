---
name: statistics-report
description: "Statistics Report: รายงานสถิติพร้อมวิธีและข้อจำกัด"
version: "1.0.0"
triggers: ["statistics-report", "statistics report", "data", "รายงานสถิติพร้อมวิธีและข้อจำกัด"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Statistics Report

Purpose: รายงานสถิติพร้อมวิธีและข้อจำกัด

## Workflow Checklist
1. Profile row counts, nulls, duplicates, and inferred column types.
2. Keep transforms deterministic and reversible with an audit note.
3. State statistical assumptions and sample-size caveats clearly.
4. Validate schema compatibility before downstream export.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `statistics-report`.
