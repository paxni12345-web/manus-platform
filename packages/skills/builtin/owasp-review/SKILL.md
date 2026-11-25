---
name: owasp-review
description: "Owasp Review: ตรวจเว็บตาม OWASP — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["owasp-review", "owasp review", "security", "ตรวจเว็บตาม", "OWASP"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Owasp Review

Purpose: ตรวจเว็บตาม OWASP

## Workflow Checklist
1. Apply least-privilege and explicit trust-boundary checks first.
2. Redact emails, phones, tokens, and national IDs in outputs.
3. Cite OWASP/STRIDE/PDPA standards with concrete mitigations.
4. Require human approval before any external mutation.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `owasp-review`.
