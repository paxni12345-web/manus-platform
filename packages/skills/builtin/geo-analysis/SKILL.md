---
name: geo-analysis
description: "Geo Analysis: วิเคราะห์ข้อมูลพิกัด/แผนที่"
version: "1.0.0"
triggers: ["geo-analysis", "geo analysis", "data", "วิเคราะห์ข้อมูลพิกัด", "แผนที่"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Geo Analysis

Purpose: วิเคราะห์ข้อมูลพิกัด/แผนที่

## Workflow Checklist
1. Profile row counts, nulls, duplicates, and inferred column types.
2. Keep transforms deterministic and reversible with an audit note.
3. State statistical assumptions and sample-size caveats clearly.
4. Validate schema compatibility before downstream export.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `geo-analysis`.
