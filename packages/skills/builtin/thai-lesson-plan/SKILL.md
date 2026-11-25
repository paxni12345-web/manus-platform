---
name: thai-lesson-plan
description: "Thai Lesson Plan: แผนการสอนไทย — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["thai-lesson-plan", "thai lesson plan", "thai", "แผนการสอนไทย"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Thai Lesson Plan

Purpose: แผนการสอนไทย

## Workflow Checklist
1. Normalize Thai vowels/tone marks and strip zero-width chars.
2. Convert Buddhist Era (BE = CE + 543) dates explicitly.
3. Attach clear non-legal/non-tax disclaimer on regulatory guides.
4. Mask raw 13-digit Thai National IDs in logs and summaries.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `thai-lesson-plan`.
