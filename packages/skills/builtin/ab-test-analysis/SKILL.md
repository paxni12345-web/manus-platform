---
name: ab-test-analysis
description: "Ab Test Analysis: วิเคราะห์ A/B test (ขนาดตัวอย่าง, significance)"
version: "1.0.0"
triggers: ["ab-test-analysis", "ab test analysis", "data", "วิเคราะห์", "test", "ขนาดตัวอย่าง"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Ab Test Analysis

Purpose: วิเคราะห์ A/B test (ขนาดตัวอย่าง, significance)

## Workflow Checklist
1. Profile row counts, nulls, duplicates, and inferred column types.
2. Keep transforms deterministic and reversible with an audit note.
3. State statistical assumptions and sample-size caveats clearly.
4. Validate schema compatibility before downstream export.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `ab-test-analysis`.
