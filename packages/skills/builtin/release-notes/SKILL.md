---
name: release-notes
description: "Release Notes: release notes จาก git log/ticket"
version: "1.0.0"
triggers: ["release-notes", "release notes", "writing_life", "release", "notes", "จาก"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Release Notes

Purpose: release notes จาก git log/ticket

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `release-notes`.
