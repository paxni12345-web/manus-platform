---
name: browser-form-filler
description: "Browser Form Filler: กรอกฟอร์มเว็บ (หยุดรอเมื่อต้องส่ง/จ่ายเงิน)"
version: "1.0.0"
triggers: ["browser-form-filler", "browser form filler", "research_web", "กรอกฟอร์มเว็บ", "หยุดรอเมื่อต้องส่ง", "จ่ายเงิน"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Browser Form Filler

Purpose: กรอกฟอร์มเว็บ (หยุดรอเมื่อต้องส่ง/จ่ายเงิน)

## Workflow Checklist
1. Cross-check claims against independent primary sources.
2. Separate observed citations with dates from assumptions.
3. Respect robots/ToS; request takeover on login or CAPTCHA.
4. Summarize comparable metrics in a structured markdown table.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `browser-form-filler`.
