---
name: market-sizing
description: "Market Sizing: ประเมินขนาดตลาด (TAM/SAM/SOM) พร้อมสมมติฐาน"
version: "1.0.0"
triggers: ["market-sizing", "market sizing", "research_web", "ประเมินขนาดตลาด", "TAM", "SAM"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Market Sizing

Purpose: ประเมินขนาดตลาด (TAM/SAM/SOM) พร้อมสมมติฐาน

## Workflow Checklist
1. Cross-check claims against independent primary sources.
2. Separate observed citations with dates from assumptions.
3. Respect robots/ToS; request takeover on login or CAPTCHA.
4. Summarize comparable metrics in a structured markdown table.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `market-sizing`.
