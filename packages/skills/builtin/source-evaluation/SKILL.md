---
name: source-evaluation
description: "Source Evaluation: ประเมินความน่าเชื่อถือของแหล่งข้อมูล"
version: "1.0.0"
triggers: ["source-evaluation", "source evaluation", "research_web", "ประเมินความน่าเชื่อถือของแหล่งข้อมูล"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Source Evaluation

Purpose: ประเมินความน่าเชื่อถือของแหล่งข้อมูล

## Workflow Checklist
1. Cross-check claims against independent primary sources.
2. Separate observed citations with dates from assumptions.
3. Respect robots/ToS; request takeover on login or CAPTCHA.
4. Summarize comparable metrics in a structured markdown table.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `source-evaluation`.
