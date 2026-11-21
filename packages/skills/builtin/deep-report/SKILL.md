---
name: deep-report
description: Plan and synthesize comprehensive multi-section reports using structured outlines, subagents, and citations.
version: 1.0.0
triggers: [deep report, comprehensive report, รายงานเชิงลึก]
permissions:
  tools: [spawn_subagent, web_search, file_write, pdf_create]
---

# Deep Report Skill

1. Draft a clear section outline and research questions before writing prose.
2. Delegate independent research streams to subagents (`spawn_subagent`) within budget caps.
3. Reconcile conflicting numbers across subagent findings and preserve every citation.
4. Deliver a cohesive executive summary, detailed analysis, and clean PDF/Markdown deliverable.
