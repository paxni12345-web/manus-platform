---
name: gif-maker
description: "Gif Maker: ทำ GIF — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["gif-maker", "gif maker", "media_design", "ทำ", "GIF"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Gif Maker

Purpose: ทำ GIF

## Workflow Checklist
1. Preserve source aspect ratio, contrast, and readable type.
2. Output structured timelines and layout tokens cleanly.
3. Keep intermediate asset paths strictly inside task workspace.
4. Verify caption and alt-text accessibility requirements.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `gif-maker`.
