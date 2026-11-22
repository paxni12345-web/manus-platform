"""Unit tests for links_alive checker."""

from __future__ import annotations

import pytest

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.links_alive.checker import LinksAliveChecker
from packages.contracts.verify import CheckOutcome, CriteriaItem, EvidenceRef


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_links",
        text="External links alive",
        checker="links_alive",
        params=params,
    )


@pytest.mark.unit
async def test_links_alive_passes_with_probe_results_and_evidence() -> None:
    checker = LinksAliveChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "links_alive"

    res1 = await checker.check(
        _criterion(
            {
                "urls": ["https://example.org/a", "https://example.org/b"],
                "probe_results": {
                    "https://example.org/a": 200,
                    "https://example.org/b": 301,
                },
            }
        ),
        [],
    )
    assert res1.outcome == CheckOutcome.pass_

    res2 = await checker.check(
        _criterion({"text": "อ้างอิง https://example.org/th"}),
        [
            EvidenceRef(
                kind="http_probe",
                source_url="https://example.org/th",
                snippet="HTTP 200 OK",
            )
        ],
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_links_alive_fails_404_and_uncertain_without_probes() -> None:
    checker = LinksAliveChecker()

    res_404 = await checker.check(
        _criterion(
            {
                "urls": ["https://example.org/dead"],
                "probe_results": {"https://example.org/dead": 404},
            }
        ),
        [],
    )
    assert res_404.outcome == CheckOutcome.fail
    assert res_404.location == "https://example.org/dead"

    res_malformed = await checker.check(_criterion({"urls": ["http://"]}), [])
    assert res_malformed.outcome == CheckOutcome.fail
    assert res_malformed.location == "http://"

    res_uncertain = await checker.check(
        _criterion({"urls": ["https://example.org/unprobed"]}), []
    )
    assert res_uncertain.outcome == CheckOutcome.uncertain
