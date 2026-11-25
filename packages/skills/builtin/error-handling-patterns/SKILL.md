---
name: error-handling-patterns
description: "Error Handling Patterns: รูปแบบจัดการ error"
version: "1.0.0"
triggers: ["error-handling-patterns", "error handling patterns", "engineering", "รูปแบบจัดการ", "error"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Error Handling Patterns

Purpose: รูปแบบจัดการ error

## Workflow Checklist
1. Follow strict typing, narrow interfaces, and clear error handling.
2. Avoid unsafe shell/eval calls and unpinned external fetches.
3. Verify behavior with repeatable unit tests and dry-run modes.
4. Keep config portable across local dev and CI environments.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `error-handling-patterns`.
