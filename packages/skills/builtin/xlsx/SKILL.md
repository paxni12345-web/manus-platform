---
name: xlsx
description: Build Excel (.xlsx) workbooks with live formulas, summary sheets, and formula error scanning.
version: 1.0.0
triggers: [xlsx, excel, spreadsheet, ตารางคำนวณ]
permissions:
  tools: [xlsx_create, shell_exec]
---

# XLSX Spreadsheet Skill

1. Use Excel formulas (`SUM`, `AVERAGE`, `IF`, `XLOOKUP`) instead of hardcoded calculated values.
2. Place executive KPIs on a dedicated `Summary` tab with consistent currency/percentage formatting.
3. Escape user-supplied strings starting with `=`, `+`, `-`, `@` to prevent formula injection.
4. Run `scripts/scan_formulas.py <workbook.xlsx>` to catch `#REF!`, `#DIV/0!`, `#VALUE!`, `#NAME?`, or `#N/A` errors before delivery.
