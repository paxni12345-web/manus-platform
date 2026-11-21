---
name: data-analysis
description: Profile, clean, analyze, and chart tabular datasets while documenting assumptions and limitations.
version: 1.0.0
triggers: [csv, data analysis, chart, dataset, วิเคราะห์ข้อมูล]
permissions:
  tools: [python_exec, chart_create, file_read]
---

# Data Analysis Skill

1. Profile first: run `scripts/profile_csv.py <data.csv>` to inspect row count, nulls, duplicates, and column types.
2. Clean explicitly: document how missing values, outliers, and currency/date formats are normalized.
3. Generate clear charts (`chart_create`) with Thai/English labels, units, and non-overlapping legends.
4. Summarize key findings with exact numbers and state data limitations or sample biases.
