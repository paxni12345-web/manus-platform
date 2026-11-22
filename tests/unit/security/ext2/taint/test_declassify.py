"""Unit tests for explicit, audited taint declassification."""

from __future__ import annotations

import pytest

from packages.contracts.security_ext2 import TaintSource
from packages.security.ext2.taint.declassify import (
    DeclassificationError,
    DeclassificationRecord,
    DeclassificationRequest,
    declassify_label,
)
from packages.security.ext2.taint.labels import is_untrusted, make_label


def test_no_silent_declassification_allowed() -> None:
    lbl = make_label(TaintSource.untrusted_web, origin_ref="https://site.local")
    req = DeclassificationRequest(
        content_digest="sha256:abc",
        label=lbl,
        target_sink="send_email",
        user_id="user_1",
        confirmed=False,
        reason="trying silent",
    )
    with pytest.raises(DeclassificationError):
        declassify_label(req)


def test_explicit_declassification_records_audit() -> None:
    lbl = make_label(TaintSource.untrusted_web, origin_ref="https://site.local")
    audit: list[DeclassificationRecord] = []
    req = DeclassificationRequest(
        content_digest="sha256:abc",
        label=lbl,
        target_sink="send_email",
        user_id="user_1",
        confirmed=True,
        reason="User verified recipient address",
    )
    new_lbl, record = declassify_label(req, audit_log=audit)
    assert new_lbl.declassified is True
    assert new_lbl.approved_by == "user_1"
    assert is_untrusted(new_lbl) is False
    assert len(audit) == 1
    assert audit[0] == record


def test_secret_cannot_be_declassified() -> None:
    lbl = make_label(TaintSource.secret)
    req = DeclassificationRequest(
        content_digest="sha256:sec",
        label=lbl,
        target_sink="send_email",
        user_id="user_1",
        confirmed=True,
        reason="override",
    )
    with pytest.raises(DeclassificationError):
        declassify_label(req)
