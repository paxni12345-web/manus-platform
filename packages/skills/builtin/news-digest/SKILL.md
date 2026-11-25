---
name: news-digest
description: "News Digest: สรุปข่าวรายวัน/สัปดาห์ตามหัวข้อ"
version: "1.0.0"
triggers: ["news-digest", "news digest", "research_web", "สรุปข่าวรายวัน", "สัปดาห์ตามหัวข้อ"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# News Digest

Purpose: สรุปข่าวรายวัน/สัปดาห์ตามหัวข้อ

## Workflow Checklist
1. Cross-check claims against independent primary sources.
2. Separate observed citations with dates from assumptions.
3. Respect robots/ToS; request takeover on login or CAPTCHA.
4. Summarize comparable metrics in a structured markdown table.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `news-digest`.
