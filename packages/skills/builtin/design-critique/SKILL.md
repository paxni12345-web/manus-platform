---
name: design-critique
description: "Design Critique: วิจารณ์งานออกแบบอย่างสร้างสรรค์"
version: "1.0.0"
triggers: ["design-critique", "design critique", "media_design", "วิจารณ์งานออกแบบอย่างสร้างสรรค์"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Design Critique

Purpose: วิจารณ์งานออกแบบอย่างสร้างสรรค์

## Workflow Checklist
1. Preserve source aspect ratio, contrast, and readable type.
2. Output structured timelines and layout tokens cleanly.
3. Keep intermediate asset paths strictly inside task workspace.
4. Verify caption and alt-text accessibility requirements.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `design-critique`.
