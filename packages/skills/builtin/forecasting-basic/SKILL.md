---
name: forecasting-basic
description: "Forecasting Basic: พยากรณ์อนุกรมเวลาเบื้องต้นพร้อมช่วงความไม่แน่นอน"
version: "1.0.0"
triggers: ["forecasting-basic", "forecasting basic", "data", "พยากรณ์อนุกรมเวลาเบื้องต้นพร้อมช่วงความไม่แน่นอน"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Forecasting Basic

Purpose: พยากรณ์อนุกรมเวลาเบื้องต้นพร้อมช่วงความไม่แน่นอน

## Workflow Checklist
1. Profile row counts, nulls, duplicates, and inferred column types.
2. Keep transforms deterministic and reversible with an audit note.
3. State statistical assumptions and sample-size caveats clearly.
4. Validate schema compatibility before downstream export.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `forecasting-basic`.
