---
name: travel-itinerary
description: "Travel Itinerary: แผนเที่ยวรายวัน — structured checklist and pre-flight validation helper."
version: "1.0.0"
triggers: ["travel-itinerary", "travel itinerary", "research_web", "แผนเที่ยวรายวัน"]
permissions:
  tools: ["file_read"]
  network: []
  connectors: []
files:
  - "SKILL.md"
  - "scripts/run.py"
---

# Travel Itinerary

Purpose: แผนเที่ยวรายวัน

## Workflow Checklist
1. Cross-check claims against independent primary sources.
2. Separate observed citations with dates from assumptions.
3. Respect robots/ToS; request takeover on login or CAPTCHA.
4. Summarize comparable metrics in a structured markdown table.

## Verification Helper
Run `scripts/run.py` with structured JSON input to produce a deterministic execution checklist and pre-flight validation report for `travel-itinerary`.
