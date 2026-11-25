---
name: meal-planner
description: "Meal Planner: แผนมื้ออาหาร + รายการซื้อ"
version: "1.0.0"
triggers: ["meal-planner", "meal planner", "writing_life", "แผนมื้ออาหาร", "รายการซื้อ"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Meal Planner

Purpose: แผนมื้ออาหาร + รายการซื้อ

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `meal-planner`.
