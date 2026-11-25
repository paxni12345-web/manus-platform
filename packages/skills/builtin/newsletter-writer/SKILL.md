---
name: newsletter-writer
description: "Newsletter Writer: จดหมายข่าวตามโทนแบรนด์"
version: "1.0.0"
triggers: ["newsletter-writer", "newsletter writer", "research_web", "จดหมายข่าวตามโทนแบรนด์"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Newsletter Writer

Purpose: จดหมายข่าวตามโทนแบรนด์

## Workflow Checklist
1. Cross-check claims against independent primary sources.
2. Separate observed citations with dates from assumptions.
3. Respect robots/ToS; request takeover on login or CAPTCHA.
4. Summarize comparable metrics in a structured markdown table.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `newsletter-writer`.
