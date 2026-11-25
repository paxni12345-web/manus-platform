---
name: git-history-cleanup
description: "Git History Cleanup: จัดการ git history อย่างปลอดภัย"
version: "1.0.0"
triggers: ["git-history-cleanup", "git history cleanup", "engineering", "จัดการ", "git", "history"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Git History Cleanup

Purpose: จัดการ git history อย่างปลอดภัย

## Workflow Checklist
1. Follow strict typing, narrow interfaces, and clear error handling.
2. Avoid unsafe shell/eval calls and unpinned external fetches.
3. Verify behavior with repeatable unit tests and dry-run modes.
4. Keep config portable across local dev and CI environments.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `git-history-cleanup`.
