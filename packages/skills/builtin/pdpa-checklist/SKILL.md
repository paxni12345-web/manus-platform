---
name: pdpa-checklist
description: "Pdpa Checklist: เช็กลิสต์ PDPA — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["pdpa-checklist", "pdpa checklist", "security", "เช็กลิสต์", "PDPA"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Pdpa Checklist

Purpose: เช็กลิสต์ PDPA

## Workflow Checklist
1. Apply least-privilege and explicit trust-boundary checks first.
2. Redact emails, phones, tokens, and national IDs in outputs.
3. Cite OWASP/STRIDE/PDPA standards with concrete mitigations.
4. Require human approval before any external mutation.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `pdpa-checklist`.
