---
name: bash-script
description: "Bash Script: สคริปต์ bash ที่ปลอดภัย (set -euo pipefail)"
version: "1.0.0"
triggers: ["bash-script", "bash script", "engineering", "สคริปต์", "bash", "ที่ปลอดภัย"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Bash Script

Purpose: สคริปต์ bash ที่ปลอดภัย (set -euo pipefail)

## Workflow Checklist
1. Follow strict typing, narrow interfaces, and clear error handling.
2. Avoid unsafe shell/eval calls and unpinned external fetches.
3. Verify behavior with repeatable unit tests and dry-run modes.
4. Keep config portable across local dev and CI environments.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `bash-script`.
