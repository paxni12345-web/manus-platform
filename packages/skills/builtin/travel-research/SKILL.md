---
name: travel-research
description: "Travel Research: ค้นข้อมูลท่องเที่ยว"
version: "1.0.0"
triggers: ["travel-research", "travel research", "research_web", "ค้นข้อมูลท่องเที่ยว"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Travel Research

Purpose: ค้นข้อมูลท่องเที่ยว

## Workflow Checklist
1. Cross-check claims against independent primary sources.
2. Separate observed citations with dates from assumptions.
3. Respect robots/ToS; request takeover on login or CAPTCHA.
4. Summarize comparable metrics in a structured markdown table.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `travel-research`.
