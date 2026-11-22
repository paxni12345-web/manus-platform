"""Unit tests for taint labels and conservative lattice joins."""

from __future__ import annotations

from packages.contracts.security_ext2 import TaintSource
from packages.security.ext2.taint.labels import (
    highest_risk_source,
    is_untrusted,
    join_labels,
    make_label,
    source_rank,
)


def test_join_labels_keeps_highest_risk_taint() -> None:
    trusted = make_label(TaintSource.trusted_user, origin_ref="user:1")
    web = make_label(TaintSource.untrusted_web, origin_ref="https://example.com")
    joined = join_labels(trusted, web)

    assert TaintSource.trusted_user in joined.sources
    assert TaintSource.untrusted_web in joined.sources
    assert highest_risk_source(joined) == TaintSource.untrusted_web
    assert is_untrusted(joined) is True
    assert joined.declassified is False


def test_secret_outranks_all_and_blocks_declassification() -> None:
    web = make_label(TaintSource.untrusted_web, declassified=True, approved_by="u1")
    secret = make_label(TaintSource.secret, origin_ref="vault:key")
    joined = join_labels(web, secret)

    assert highest_risk_source(joined) == TaintSource.secret
    assert source_rank(TaintSource.secret) > source_rank(TaintSource.untrusted_web)
    assert joined.declassified is False
    assert joined.approved_by is None
