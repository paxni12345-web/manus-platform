---
name: citation-formatting
description: "Citation Formatting: จัดรูปแบบอ้างอิง (APA/IEEE/ไทย)"
version: "1.0.0"
triggers: ["citation-formatting", "citation formatting", "research_web", "จัดรูปแบบอ้างอิง", "APA", "IEEE"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Citation Formatting

Purpose: จัดรูปแบบอ้างอิง (APA/IEEE/ไทย)

## Workflow Checklist
1. Cross-check claims against independent primary sources.
2. Separate observed citations with dates from assumptions.
3. Respect robots/ToS; request takeover on login or CAPTCHA.
4. Summarize comparable metrics in a structured markdown table.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `citation-formatting`.
