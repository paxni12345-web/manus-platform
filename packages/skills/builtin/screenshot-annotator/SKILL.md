---
name: screenshot-annotator
description: "Screenshot Annotator: ทำ annotation บนภาพหน้าจอ"
version: "1.0.0"
triggers: ["screenshot-annotator", "screenshot annotator", "media_design", "ทำ", "annotation", "บนภาพหน้าจอ"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Screenshot Annotator

Purpose: ทำ annotation บนภาพหน้าจอ

## Workflow Checklist
1. Preserve source aspect ratio, contrast, and readable type.
2. Output structured timelines and layout tokens cleanly.
3. Keep intermediate asset paths strictly inside task workspace.
4. Verify caption and alt-text accessibility requirements.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `screenshot-annotator`.
