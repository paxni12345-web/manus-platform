---
name: price-comparison
description: "Price Comparison: เปรียบเทียบราคาหลายร้าน"
version: "1.0.0"
triggers: ["price-comparison", "price comparison", "research_web", "เปรียบเทียบราคาหลายร้าน"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Price Comparison

Purpose: เปรียบเทียบราคาหลายร้าน

## Workflow Checklist
1. Cross-check claims against independent primary sources.
2. Separate observed citations with dates from assumptions.
3. Respect robots/ToS; request takeover on login or CAPTCHA.
4. Summarize comparable metrics in a structured markdown table.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `price-comparison`.
