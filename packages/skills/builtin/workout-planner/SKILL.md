---
name: workout-planner
description: "Workout Planner: แผนออกกำลังกายทั่วไป (ไม่ใช่คำแนะนำทางการแพทย์)"
version: "1.0.0"
triggers: ["workout-planner", "workout planner", "writing_life", "แผนออกกำลังกายทั่วไป", "ไม่ใช่คำแนะนำทางการแพทย์"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Workout Planner

Purpose: แผนออกกำลังกายทั่วไป (ไม่ใช่คำแนะนำทางการแพทย์)

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `workout-planner`.
