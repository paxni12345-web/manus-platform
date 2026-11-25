---
name: trend-report
description: "Trend Report: รายงานเทรนด์พร้อมแหล่งอ้างอิง"
version: "1.0.0"
triggers: ["trend-report", "trend report", "research_web", "รายงานเทรนด์พร้อมแหล่งอ้างอิง"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Trend Report

Purpose: รายงานเทรนด์พร้อมแหล่งอ้างอิง

## Workflow Checklist
1. Cross-check claims against independent primary sources.
2. Separate observed citations with dates from assumptions.
3. Respect robots/ToS; request takeover on login or CAPTCHA.
4. Summarize comparable metrics in a structured markdown table.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `trend-report`.
