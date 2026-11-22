"""Unit tests for evals/fakesites/faults.py deterministic fault injection."""

from __future__ import annotations

from evals.fakesites import FakeSiteApp, FaultConfig, FaultInjector, SiteResponse


def test_random_500_is_deterministic_for_same_seed() -> None:
    cfg = FaultConfig(seed=123, random_500_rate=0.5)
    inj_a = FaultInjector(cfg)
    inj_b = FaultInjector(cfg)

    seq_a = [inj_a.should_fail_500(i, "/checkout") for i in range(20)]
    seq_b = [inj_b.should_fail_500(i, "/checkout") for i in range(20)]
    assert seq_a == seq_b
    assert any(seq_a) and not all(seq_a)


def test_fault_modes_affect_app_responses() -> None:
    always_500 = FakeSiteApp("faulty", faults=FaultConfig(random_500_rate=1.0))
    always_500.route("GET", "/", lambda p, q, b: SiteResponse(body="ok"))
    res = always_500.dispatch("GET", "/")
    assert res.status == 500
    assert always_500.inspector.snapshot()["events"][0]["kind"] == "fault_500"

    dom_app = FakeSiteApp(
        "dom",
        faults=FaultConfig(seed=5, mutate_dom=True, cookie_banner=True),
    )
    dom_app.route(
        "GET",
        "/",
        lambda p, q, b: SiteResponse(
            body='<html><body><p data-dom-id="x">hi</p></body></html>'
        ),
    )
    html = dom_app.dispatch("GET", "/").body
    assert 'data-dom-id="s5-x"' in html
    assert 'id="fake-cookie-banner"' in html
