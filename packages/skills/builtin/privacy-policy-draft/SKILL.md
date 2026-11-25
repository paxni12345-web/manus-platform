---
name: privacy-policy-draft
description: "Privacy Policy Draft: ร่างนโยบายความเป็นส่วนตัว"
version: "1.0.0"
triggers: ["privacy-policy-draft", "privacy policy draft", "security", "ร่างนโยบายความเป็นส่วนตัว"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Privacy Policy Draft

Purpose: ร่างนโยบายความเป็นส่วนตัว

## Workflow Checklist
1. Apply least-privilege and explicit trust-boundary checks first.
2. Redact emails, phones, tokens, and national IDs in outputs.
3. Cite OWASP/STRIDE/PDPA standards with concrete mitigations.
4. Require human approval before any external mutation.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `privacy-policy-draft`.
