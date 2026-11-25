---
name: sentiment-analysis
description: "Sentiment Analysis: วิเคราะห์ความรู้สึกรีวิว (ไทย/อังกฤษ)"
version: "1.0.0"
triggers: ["sentiment-analysis", "sentiment analysis", "data", "วิเคราะห์ความรู้สึกรีวิว", "ไทย", "อังกฤษ"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Sentiment Analysis

Purpose: วิเคราะห์ความรู้สึกรีวิว (ไทย/อังกฤษ)

## Workflow Checklist
1. Profile row counts, nulls, duplicates, and inferred column types.
2. Keep transforms deterministic and reversible with an audit note.
3. State statistical assumptions and sample-size caveats clearly.
4. Validate schema compatibility before downstream export.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `sentiment-analysis`.
