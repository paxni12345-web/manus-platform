---
name: csv-cleaning
description: "Csv Cleaning: ล้างข้อมูล CSV (ซ้ำ ว่าง ชนิดข้อมูล) พร้อมรายงานการเปลี่ยนแปลง"
version: "1.0.0"
triggers: ["csv-cleaning", "csv cleaning", "data", "ล้างข้อมูล", "CSV", "ซ้ำ"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Csv Cleaning

Purpose: ล้างข้อมูล CSV (ซ้ำ ว่าง ชนิดข้อมูล) พร้อมรายงานการเปลี่ยนแปลง

## Workflow Checklist
1. Profile row counts, nulls, duplicates, and inferred column types.
2. Keep transforms deterministic and reversible with an audit note.
3. State statistical assumptions and sample-size caveats clearly.
4. Validate schema compatibility before downstream export.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `csv-cleaning`.
