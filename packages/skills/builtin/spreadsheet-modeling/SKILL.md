---
name: spreadsheet-modeling
description: Build auditable financial models in Excel with separated assumptions, dynamic formulas, and sensitivity tables.
version: 1.0.0
triggers: [financial model, sensitivity, forecast, แบบจำลองการเงิน]
permissions:
  tools: [xlsx_create, python_exec, shell_exec]
---

# Spreadsheet Financial Modeling Skill

1. Separate `Assumptions`, `Model`, `Outputs`, and `Sensitivity` into distinct, clearly labeled tabs.
2. Color-code hardcoded inputs vs formula cells and avoid mixing constants inside formulas.
3. Include a 2-way sensitivity table (e.g., growth rate vs margin or discount rate).
4. Validate all formulas via `xlsx/scripts/scan_formulas.py` so zero formula errors ship.
