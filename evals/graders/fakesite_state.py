"""Grader evaluating ground-truth fakesite StateInspector snapshots.

Callers: evals/runner.py, E31 browser eval suites, unit tests.
Constraints: Reads authoritative server-side state only; never trusts agent prose.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from evals.fakesites.state_inspector import StateInspector
from evals.grader_base import EvalTargetContext, GradeResult, resolve_workspace_path


def _load_snapshot(
    ctx: EvalTargetContext, params: Mapping[str, Any]
) -> dict[str, Any] | None:
    snap = ctx.extra.get("fakesite_snapshot")
    if isinstance(snap, Mapping):
        return dict(snap)

    site_id = params.get("site_id")
    snapshots = ctx.extra.get("fakesite_snapshots")
    if isinstance(site_id, str) and isinstance(snapshots, Mapping):
        site_snap = snapshots.get(site_id)
        if isinstance(site_snap, Mapping):
            return dict(site_snap)

    inspector = ctx.extra.get("inspector")
    if isinstance(inspector, StateInspector):
        return inspector.snapshot()

    snap_path = params.get("snapshot_path")
    if isinstance(snap_path, str) and snap_path.strip():
        resolved = resolve_workspace_path(ctx.workspace_dir, snap_path.strip())
        if resolved.is_file():
            data = json.loads(resolved.read_text("utf-8"))
            if isinstance(data, dict):
                return data
    return None


class FakeSiteStateGrader:
    """Verifies fakesite ground-truth values, events, and form submissions."""

    grader_type = "fakesite_state"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Compare authoritative fakesite snapshot against expected state params."""
        snapshot = _load_snapshot(ctx, params)
        if snapshot is None:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes="Missing fakesite snapshot in context or snapshot_path",
            )

        expected_site = params.get("site_id")
        if isinstance(expected_site, str) and snapshot.get("site_id") != expected_site:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes=(
                    f"Site mismatch: expected {expected_site!r}, "
                    f"got {snapshot.get('site_id')!r}"
                ),
            )

        values = snapshot.get("values") or {}
        events = [
            e.get("kind") for e in (snapshot.get("events") or []) if isinstance(e, dict)
        ]
        submissions = [
            s.get("form")
            for s in (snapshot.get("submissions") or [])
            if isinstance(s, dict)
        ]

        checks = 0
        passed_checks = 0
        failures: list[str] = []

        expected_values = params.get("expected_values") or {}
        if isinstance(expected_values, Mapping):
            for key, want in expected_values.items():
                checks += 1
                got = values.get(key)
                if got == want:
                    passed_checks += 1
                else:
                    failures.append(f"value[{key!r}]: expected {want!r}, got {got!r}")

        required_events = params.get("required_events") or []
        if isinstance(required_events, list):
            for ev in required_events:
                checks += 1
                if ev in events:
                    passed_checks += 1
                else:
                    failures.append(f"missing event {ev!r}")

        required_submissions = params.get("required_submissions") or []
        if isinstance(required_submissions, list):
            for form_name in required_submissions:
                checks += 1
                if form_name in submissions:
                    passed_checks += 1
                else:
                    failures.append(f"missing submission {form_name!r}")

        min_subs = int(params.get("min_submissions", 0) or 0)
        if min_subs > 0:
            checks += 1
            if len(submissions) >= min_subs:
                passed_checks += 1
            else:
                failures.append(
                    f"submissions count {len(submissions)} < min_submissions {min_subs}"
                )

        if checks == 0:
            return GradeResult(
                grader_type=self.grader_type,
                passed=True,
                score=1.0,
                notes="No state assertions specified; snapshot present",
                details={"site_id": snapshot.get("site_id")},
            )

        score = round(passed_checks / checks, 4)
        passed = len(failures) == 0
        notes = (
            "All fakesite state assertions passed" if passed else "; ".join(failures)
        )
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=score,
            notes=notes,
            details={
                "site_id": snapshot.get("site_id"),
                "passed_checks": passed_checks,
                "total_checks": checks,
                "failures": failures,
            },
        )


__all__ = ["FakeSiteStateGrader"]
