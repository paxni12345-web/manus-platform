---
name: fact-check
description: "Fact Check: ตรวจข้ออ้างกับแหล่งข้อมูล"
version: "1.0.0"
triggers: ["fact-check", "fact check", "research_web", "ตรวจข้ออ้างกับแหล่งข้อมูล"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Fact Check

Purpose: ตรวจข้ออ้างกับแหล่งข้อมูล

## Workflow Checklist
1. Cross-check claims against independent primary sources.
2. Separate observed citations with dates from assumptions.
3. Respect robots/ToS; request takeover on login or CAPTCHA.
4. Summarize comparable metrics in a structured markdown table.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `fact-check`.
