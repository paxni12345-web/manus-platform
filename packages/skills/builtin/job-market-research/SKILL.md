---
name: job-market-research
description: "Job Market Research: วิเคราะห์ตลาดงาน/เงินเดือนที่เปิดเผย"
version: "1.0.0"
triggers: ["job-market-research", "job market research", "research_web", "วิเคราะห์ตลาดงาน", "เงินเดือนที่เปิดเผย"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Job Market Research

Purpose: วิเคราะห์ตลาดงาน/เงินเดือนที่เปิดเผย

## Workflow Checklist
1. Cross-check claims against independent primary sources.
2. Separate observed citations with dates from assumptions.
3. Respect robots/ToS; request takeover on login or CAPTCHA.
4. Summarize comparable metrics in a structured markdown table.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `job-market-research`.
