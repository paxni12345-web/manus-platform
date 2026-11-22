"""Taint labels, risk ordering, and conservative lattice join operations."""

from __future__ import annotations

from typing import Final

from packages.contracts.security_ext2 import TaintLabel, TaintSource

_SOURCE_RANK: Final[dict[TaintSource, int]] = {
    TaintSource.trusted_user: 0,
    TaintSource.memory: 1,
    TaintSource.untrusted_tool: 2,
    TaintSource.untrusted_file: 3,
    TaintSource.untrusted_web: 4,
    TaintSource.secret: 5,
}

UNTRUSTED_SOURCES: Final[frozenset[TaintSource]] = frozenset(
    {
        TaintSource.untrusted_web,
        TaintSource.untrusted_file,
        TaintSource.untrusted_tool,
    }
)

HIGH_RISK_SOURCES: Final[frozenset[TaintSource]] = frozenset(
    {
        TaintSource.secret,
        TaintSource.untrusted_web,
        TaintSource.untrusted_file,
        TaintSource.untrusted_tool,
    }
)


def source_rank(source: TaintSource) -> int:
    """Return numeric risk rank for a TaintSource (higher means riskier)."""
    return _SOURCE_RANK[source]


def highest_risk_source(label: TaintLabel) -> TaintSource:
    """Return the highest-risk TaintSource present in a label."""
    if not label.sources:
        return TaintSource.trusted_user
    return max(label.sources, key=source_rank)


def has_secret(label: TaintLabel) -> bool:
    """Return True if the label carries secret taint."""
    return TaintSource.secret in label.sources


def is_untrusted(label: TaintLabel) -> bool:
    """Return True if the label carries active (non-declassified) untrusted taint."""
    if label.declassified:
        return False
    return bool(label.sources & UNTRUSTED_SOURCES)


def make_label(
    sources: TaintSource | frozenset[TaintSource] | set[TaintSource],
    *,
    origin_ref: str = "",
    declassified: bool = False,
    approved_by: str | None = None,
) -> TaintLabel:
    """Construct an immutable TaintLabel from one or more TaintSource values."""
    src_set = (
        frozenset({sources}) if isinstance(sources, TaintSource) else frozenset(sources)
    )
    if not src_set:
        src_set = frozenset({TaintSource.trusted_user})
    return TaintLabel(
        sources=src_set,
        declassified=declassified,
        approved_by=approved_by,
        origin_ref=origin_ref[:512],
    )


def join_labels(*labels: TaintLabel) -> TaintLabel:
    """Conservatively join multiple TaintLabels, preserving highest-risk taint."""
    if not labels:
        return TaintLabel()

    combined_sources: set[TaintSource] = set()
    refs: list[str] = []
    all_declassified = True
    approver: str | None = None

    for lbl in labels:
        combined_sources.update(lbl.sources)
        if lbl.origin_ref and lbl.origin_ref not in refs:
            refs.append(lbl.origin_ref)
        if not lbl.declassified:
            all_declassified = False
        elif approver is None and lbl.approved_by:
            approver = lbl.approved_by

    if TaintSource.secret in combined_sources:
        all_declassified = False
        approver = None

    joined_ref = ";".join(refs)[:512]
    return TaintLabel(
        sources=frozenset(combined_sources)
        if combined_sources
        else frozenset({TaintSource.trusted_user}),
        declassified=all_declassified,
        approved_by=approver if all_declassified else None,
        origin_ref=joined_ref,
    )
