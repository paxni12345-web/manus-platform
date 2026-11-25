"""N-of-M multi-approver workflow preventing requester self-approval."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.contracts.enterprise import ApprovalRequest


class ApprovalError(PermissionError):
    """Raised on invalid approval state, expiry, or self-approval attempt."""


class MultiApproverWorkflow:
    """Manages N-of-M approval requests for sensitive enterprise operations."""

    def __init__(self) -> None:
        self._requests: dict[str, ApprovalRequest] = {}

    def create_request(
        self,
        request_id: str,
        org_id: str,
        action: str,
        requested_by: str,
        *,
        required_approvals: int = 2,
        ttl_minutes: int = 60,
        now: datetime | None = None,
    ) -> ApprovalRequest:
        """Create a new pending multi-approver request."""
        ts = now or datetime.now(UTC)
        req = ApprovalRequest(
            request_id=request_id,
            org_id=org_id,
            action=action,
            requested_by=requested_by,
            required_approvals=required_approvals,
            expires_at=ts + timedelta(minutes=ttl_minutes),
        )
        self._requests[request_id] = req
        return req

    def approve(
        self,
        request_id: str,
        approver_id: str,
        *,
        now: datetime | None = None,
    ) -> ApprovalRequest:
        """Record an approval; rejects self-approval, duplicates, and expired items."""
        req = self._get_pending(request_id, now=now)
        if approver_id == req.requested_by:
            raise ApprovalError(
                f"Requester {approver_id!r} cannot self-approve request {request_id!r}"
            )
        if approver_id in req.approvers:
            raise ApprovalError(
                f"Approver {approver_id!r} has already approved {request_id!r}"
            )
        new_approvers = [*req.approvers, approver_id]
        new_state = (
            "approved" if len(new_approvers) >= req.required_approvals else "pending"
        )
        updated = req.model_copy(
            update={"approvers": new_approvers, "state": new_state}
        )
        self._requests[request_id] = updated
        return updated

    def reject(
        self,
        request_id: str,
        rejector_id: str,
        *,
        now: datetime | None = None,
    ) -> ApprovalRequest:
        """Reject a pending approval request."""
        req = self._get_pending(request_id, now=now)
        if rejector_id == req.requested_by:
            raise ApprovalError("Use cancellation instead of self-rejection")
        updated = req.model_copy(update={"state": "rejected"})
        self._requests[request_id] = updated
        return updated

    def get_request(self, request_id: str) -> ApprovalRequest | None:
        """Retrieve an approval request by ID."""
        return self._requests.get(request_id)

    def _get_pending(
        self, request_id: str, *, now: datetime | None = None
    ) -> ApprovalRequest:
        req = self._requests.get(request_id)
        if req is None:
            raise ApprovalError(f"Unknown approval request: {request_id!r}")
        if req.state != "pending":
            raise ApprovalError(
                f"Approval request {request_id!r} is already {req.state!r}"
            )
        ts = now or datetime.now(UTC)
        if req.expires_at is not None and ts >= req.expires_at:
            self._requests[request_id] = req.model_copy(update={"state": "expired"})
            raise ApprovalError(f"Approval request {request_id!r} has expired")
        return req
