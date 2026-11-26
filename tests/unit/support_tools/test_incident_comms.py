"""Unit tests for incident communications approval gate."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError
from packages.support_tools.incident_comms import (
    IncidentCommsService,
    IncidentCommsStatus,
)


def test_incident_notice_requires_peer_approval_before_publish() -> None:
    svc = IncidentCommsService()
    draft = svc.create_draft(
        incident_id="INC-42",
        title="Elevated API Latency",
        body="We are investigating elevated API latency.",
        author_id="oncall-1",
    )
    with pytest.raises(AppError):
        svc.publish(draft.notice_id)

    with pytest.raises(AppError):
        svc.approve(draft.notice_id, approver_id="oncall-1")

    approved = svc.approve(draft.notice_id, approver_id="ic-2")
    assert approved.status == IncidentCommsStatus.approved

    published = svc.publish(draft.notice_id)
    assert published.status == IncidentCommsStatus.published
    assert published.published_at is not None
