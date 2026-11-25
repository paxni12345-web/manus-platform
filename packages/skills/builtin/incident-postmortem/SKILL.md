---
name: incident-postmortem
description: "Incident Postmortem: postmortem ไม่โทษบุคคล"
version: "1.0.0"
triggers: ["incident-postmortem", "incident postmortem", "security", "postmortem", "ไม่โทษบุคคล"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Incident Postmortem

Purpose: postmortem ไม่โทษบุคคล

## Workflow Checklist
1. Apply least-privilege and explicit trust-boundary checks first.
2. Redact emails, phones, tokens, and national IDs in outputs.
3. Cite OWASP/STRIDE/PDPA standards with concrete mitigations.
4. Require human approval before any external mutation.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `incident-postmortem`.
