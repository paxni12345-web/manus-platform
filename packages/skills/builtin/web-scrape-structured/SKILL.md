---
name: web-scrape-structured
description: "Web Scrape Structured: ดึงข้อมูลเว็บเป็นตาราง (เคารพ robots/ToS)"
version: "1.0.0"
triggers: ["web-scrape-structured", "web scrape structured", "research_web", "ดึงข้อมูลเว็บเป็นตาราง", "เคารพ", "robots"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Web Scrape Structured

Purpose: ดึงข้อมูลเว็บเป็นตาราง (เคารพ robots/ToS)

## Workflow Checklist
1. Cross-check claims against independent primary sources.
2. Separate observed citations with dates from assumptions.
3. Respect robots/ToS; request takeover on login or CAPTCHA.
4. Summarize comparable metrics in a structured markdown table.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `web-scrape-structured`.
