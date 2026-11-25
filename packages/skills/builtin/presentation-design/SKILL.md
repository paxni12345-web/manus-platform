---
name: presentation-design
description: "Presentation Design: ออกแบบสไลด์ให้อ่านง่าย"
version: "1.0.0"
triggers: ["presentation-design", "presentation design", "media_design", "ออกแบบสไลด์ให้อ่านง่าย"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Presentation Design

Purpose: ออกแบบสไลด์ให้อ่านง่าย

## Workflow Checklist
1. Preserve source aspect ratio, contrast, and readable type.
2. Output structured timelines and layout tokens cleanly.
3. Keep intermediate asset paths strictly inside task workspace.
4. Verify caption and alt-text accessibility requirements.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `presentation-design`.
