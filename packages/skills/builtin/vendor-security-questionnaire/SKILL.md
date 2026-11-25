---
name: vendor-security-questionnaire
description: "Vendor Security Questionnaire: ตอบแบบสอบถามความปลอดภัย"
version: "1.0.0"
triggers: ["vendor-security-questionnaire", "vendor security questionnaire", "security", "ตอบแบบสอบถามความปลอดภัย"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Vendor Security Questionnaire

Purpose: ตอบแบบสอบถามความปลอดภัย

## Workflow Checklist
1. Apply least-privilege and explicit trust-boundary checks first.
2. Redact emails, phones, tokens, and national IDs in outputs.
3. Cite OWASP/STRIDE/PDPA standards with concrete mitigations.
4. Require human approval before any external mutation.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `vendor-security-questionnaire`.
