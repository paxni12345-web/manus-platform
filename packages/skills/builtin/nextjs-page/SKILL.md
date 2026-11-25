---
name: nextjs-page
description: "Nextjs Page: หน้า Next.js (app router)"
version: "1.0.0"
triggers: ["nextjs-page", "nextjs page", "engineering", "หน้า", "Next", "js"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Nextjs Page

Purpose: หน้า Next.js (app router)

## Workflow Checklist
1. Follow strict typing, narrow interfaces, and clear error handling.
2. Avoid unsafe shell/eval calls and unpinned external fetches.
3. Verify behavior with repeatable unit tests and dry-run modes.
4. Keep config portable across local dev and CI environments.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `nextjs-page`.
