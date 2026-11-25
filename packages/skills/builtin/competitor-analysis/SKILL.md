---
name: competitor-analysis
description: "Competitor Analysis: วิเคราะห์คู่แข่ง"
version: "1.0.0"
triggers: ["competitor-analysis", "competitor analysis", "research_web", "วิเคราะห์คู่แข่ง"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Competitor Analysis

Purpose: วิเคราะห์คู่แข่ง

## Workflow Checklist
1. Cross-check claims against independent primary sources.
2. Separate observed citations with dates from assumptions.
3. Respect robots/ToS; request takeover on login or CAPTCHA.
4. Summarize comparable metrics in a structured markdown table.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `competitor-analysis`.
