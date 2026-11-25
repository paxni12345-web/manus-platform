---
name: business-plan
description: "Business Plan: แผนธุรกิจพร้อมตารางการเงินเบื้องต้น"
version: "1.0.0"
triggers: ["business-plan", "business plan", "writing_life", "แผนธุรกิจพร้อมตารางการเงินเบื้องต้น"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Business Plan

Purpose: แผนธุรกิจพร้อมตารางการเงินเบื้องต้น

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `business-plan`.
