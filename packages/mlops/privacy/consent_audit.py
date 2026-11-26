"""Consent audit verifying every training row has unrevoked consent."""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.mlops import ConsentScope


@dataclass(frozen=True, slots=True)
class TrainingRowConsent:
    """Training row metadata audited against current user consent state."""

    row_id: str
    trajectory_id: str
    owner_hash: str
    consent_scope: ConsentScope


@dataclass(frozen=True, slots=True)
class ConsentAuditReport:
    """Audit outcome listing valid rows and rows flagged for deletion."""

    valid_row_ids: tuple[str, ...]
    flagged_for_deletion: tuple[str, ...]
    revoked_trajectory_ids: tuple[str, ...]


class ConsentAuditor:
    """Verifies that all training rows still have active, unrevoked consent."""

    def audit(
        self,
        rows: tuple[TrainingRowConsent, ...],
        *,
        revoked_owners: frozenset[str] = frozenset(),
        revoked_trajectories: frozenset[str] = frozenset(),
    ) -> ConsentAuditReport:
        """Flag any row whose consent is none/eval_only or was revoked."""
        valid: list[str] = []
        flagged: list[str] = []
        revoked_trajs: list[str] = []

        for row in rows:
            is_revoked = (
                row.consent_scope in {ConsentScope.none, ConsentScope.eval_only}
                or row.owner_hash in revoked_owners
                or row.trajectory_id in revoked_trajectories
            )
            if is_revoked:
                flagged.append(row.row_id)
                revoked_trajs.append(row.trajectory_id)
            else:
                valid.append(row.row_id)

        return ConsentAuditReport(
            valid_row_ids=tuple(valid),
            flagged_for_deletion=tuple(flagged),
            revoked_trajectory_ids=tuple(sorted(set(revoked_trajs))),
        )
