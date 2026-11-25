---
name: thai-news-summary
description: "Thai News Summary: สรุปข่าวไทย — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["thai-news-summary", "thai news summary", "thai", "สรุปข่าวไทย"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Thai News Summary

Purpose: สรุปข่าวไทย

## Workflow Checklist
1. Normalize Thai vowels/tone marks and strip zero-width chars.
2. Convert Buddhist Era (BE = CE + 543) dates explicitly.
3. Attach clear non-legal/non-tax disclaimer on regulatory guides.
4. Mask raw 13-digit Thai National IDs in logs and summaries.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `thai-news-summary`.
