"""Evaluation Lab package for record/replay, CI gates, bisect, and reporting.

Callers: scripts/run_eval_matrix.py, CI pipelines, developer CLI, unit tests.
Constraints: Offline-safe; redacts secrets/PII before persisting cassettes.
"""

from __future__ import annotations

__all__: list[str] = []
