---
name: playwright-e2e
description: "Playwright E2E: เขียน e2e ด้วย Playwright"
version: "1.0.0"
triggers: ["playwright-e2e", "playwright e2e", "engineering", "เขียน", "e2e", "ด้วย"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Playwright E2E

Purpose: เขียน e2e ด้วย Playwright

## Workflow Checklist
1. Follow strict typing, narrow interfaces, and clear error handling.
2. Avoid unsafe shell/eval calls and unpinned external fetches.
3. Verify behavior with repeatable unit tests and dry-run modes.
4. Keep config portable across local dev and CI environments.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `playwright-e2e`.
