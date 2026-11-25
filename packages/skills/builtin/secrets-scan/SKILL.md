---
name: secrets-scan
description: "Secrets Scan: สแกน secret ในโค้ด — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["secrets-scan", "secrets scan", "security", "สแกน", "secret", "ในโค้ด"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Secrets Scan

Purpose: สแกน secret ในโค้ด

## Workflow Checklist
1. Apply least-privilege and explicit trust-boundary checks first.
2. Redact emails, phones, tokens, and national IDs in outputs.
3. Cite OWASP/STRIDE/PDPA standards with concrete mitigations.
4. Require human approval before any external mutation.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `secrets-scan`.
