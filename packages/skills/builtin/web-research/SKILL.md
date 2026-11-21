---
name: web-research
description: Conduct multi-angle web research, cross-verify sources, save structured notes, and cite every URL.
version: 1.0.0
triggers: [research, search, sources, ค้นคว้า, หาข้อมูล]
permissions:
  tools: [web_search, web_fetch, file_write]
---

# Web Research Skill

1. Formulate multiple search queries (English and Thai when relevant) to avoid single-source bias.
2. Cross-check key numbers, dates, and quotes across at least two independent primary sources.
3. Save intermediate findings to `/workspace/notes.md` with source URLs and retrieval dates.
4. Never fabricate URLs; cite only pages actually fetched and verified.
