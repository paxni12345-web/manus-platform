---
name: coding-python
description: Write clean, typed Python code using test-first verification and zero leftover temporary files.
version: 1.0.0
triggers: [python, pytest, code, bugfix, เขียนโค้ด]
permissions:
  tools: [file_read, file_write, file_edit, shell_exec]
---

# Python Coding Skill

1. Inspect existing modules and tests before editing; match repository typing and lint conventions.
2. Write or update a failing unit test first, implement the minimal clean fix, and run `pytest` + `ruff` + `mypy`.
3. Keep functions small, typed, and well-documented; avoid duplicating logic.
4. Remove temporary debug scripts or scratch artifacts from `/workspace` before finishing.
