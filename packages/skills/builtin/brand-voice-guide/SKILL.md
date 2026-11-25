---
name: brand-voice-guide
description: "Brand Voice Guide: คู่มือโทนเสียงแบรนด์"
version: "1.0.0"
triggers: ["brand-voice-guide", "brand voice guide", "writing_life", "คู่มือโทนเสียงแบรนด์"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Brand Voice Guide

Purpose: คู่มือโทนเสียงแบรนด์

## Workflow Checklist
1. Tailor tone, structure, and CTA to the target audience.
2. Verify factual claims against user notes without invention.
3. Deliver scannable headings, checklists, and clear next steps.
4. Mask sensitive personal details in external templates.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `brand-voice-guide`.
