---
name: image-prompt-writer
description: "Image Prompt Writer: เขียน prompt สร้างภาพ"
version: "1.0.0"
triggers: ["image-prompt-writer", "image prompt writer", "media_design", "เขียน", "prompt", "สร้างภาพ"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Image Prompt Writer

Purpose: เขียน prompt สร้างภาพ

## Workflow Checklist
1. Preserve source aspect ratio, contrast, and readable type.
2. Output structured timelines and layout tokens cleanly.
3. Keep intermediate asset paths strictly inside task workspace.
4. Verify caption and alt-text accessibility requirements.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `image-prompt-writer`.
