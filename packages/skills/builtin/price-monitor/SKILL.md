---
name: price-monitor
description: "Price Monitor: ตามราคาสินค้าเป็นรอบ — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["price-monitor", "price monitor", "research_web", "ตามราคาสินค้าเป็นรอบ"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Price Monitor

Purpose: ตามราคาสินค้าเป็นรอบ

## Workflow Checklist
1. Cross-check claims against independent primary sources.
2. Separate observed citations with dates from assumptions.
3. Respect robots/ToS; request takeover on login or CAPTCHA.
4. Summarize comparable metrics in a structured markdown table.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `price-monitor`.
