---
name: product-comparison
description: "Product Comparison: เปรียบเทียบสินค้าเป็นตาราง"
version: "1.0.0"
triggers: ["product-comparison", "product comparison", "research_web", "เปรียบเทียบสินค้าเป็นตาราง"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Product Comparison

Purpose: เปรียบเทียบสินค้าเป็นตาราง

## Workflow Checklist
1. Cross-check claims against independent primary sources.
2. Separate observed citations with dates from assumptions.
3. Respect robots/ToS; request takeover on login or CAPTCHA.
4. Summarize comparable metrics in a structured markdown table.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `product-comparison`.
