"""Unit tests for sandbox HTTP health probe and exponential backoff readiness waiter.

Targets: packages/sandbox/health.py (check_sandbox_health, wait_until_ready).
Invariants: Retries transient failures with exponential backoff and enforces timeout_s.
"""

from __future__ import annotations

import httpx
import pytest

from packages.sandbox.health import (
    SandboxHealthTimeoutError,
    check_sandbox_health,
    wait_until_ready,
)

pytestmark = pytest.mark.unit


async def test_check_sandbox_health_parses_status_auth_and_transport_errors() -> None:
    """check_sandbox_health sends bearer auth and classifies 200 vs 503 vs errors."""
    seen_auth: list[str] = []

    def ok_handler(request: httpx.Request) -> httpx.Response:
        seen_auth.append(request.headers.get("Authorization", ""))
        return httpx.Response(200, json={"status": "ok"})

    ok_res = await check_sandbox_health(
        "http://sandbox.local/",
        auth_token="tok-health",
        transport=httpx.MockTransport(ok_handler),
    )
    assert ok_res.healthy is True
    assert ok_res.status_code == 200
    assert seen_auth == ["Bearer tok-health"]

    def bad_handler(request: httpx.Request) -> httpx.Response:
        _ = request
        return httpx.Response(503, json={"status": "starting"})

    bad_res = await check_sandbox_health(
        "http://sandbox.local",
        transport=httpx.MockTransport(bad_handler),
    )
    assert bad_res.healthy is False
    assert bad_res.status_code == 503

    def conn_err_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    err_res = await check_sandbox_health(
        "http://sandbox.local",
        transport=httpx.MockTransport(conn_err_handler),
    )
    assert err_res.healthy is False
    assert err_res.last_error is not None and "refused" in err_res.last_error


async def test_wait_until_ready_immediate_success() -> None:
    """wait_until_ready returns on first attempt when probe is immediately healthy."""
    calls = 0

    async def probe() -> bool:
        nonlocal calls
        calls += 1
        return True

    res = await wait_until_ready("http://sandbox.local", probe=probe, timeout_s=5.0)
    assert res.healthy is True
    assert res.attempts == 1
    assert calls == 1


async def test_wait_until_ready_exponential_backoff_to_healthy() -> None:
    """Transient probe failures retry with exponential backoff up to max_delay_s."""
    now_t = 0.0
    recorded_sleeps: list[float] = []
    outcomes: list[bool | Exception] = [
        False,
        RuntimeError("booting"),
        False,
        True,
    ]

    async def probe() -> bool:
        nxt = outcomes.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt

    async def fake_sleep(delay: float) -> None:
        nonlocal now_t
        recorded_sleeps.append(round(delay, 4))
        now_t += delay

    res = await wait_until_ready(
        "http://sandbox.local",
        timeout_s=5.0,
        initial_delay_s=0.1,
        max_delay_s=0.25,
        backoff_factor=2.0,
        probe=probe,
        clock=lambda: now_t,
        sleep=fake_sleep,
    )
    assert res.healthy is True
    assert res.attempts == 4
    assert recorded_sleeps == [0.1, 0.2, 0.25]


async def test_wait_until_ready_raises_timeout_and_validates_args() -> None:
    """Exceeded deadline raises SandboxHealthTimeoutError with bounded backoff sleep."""
    now_t = 0.0
    sleeps: list[float] = []

    async def always_false() -> bool:
        return False

    async def fake_sleep(delay: float) -> None:
        nonlocal now_t
        sleeps.append(round(delay, 4))
        now_t += delay

    with pytest.raises(SandboxHealthTimeoutError, match="not ready within 0.35s"):
        await wait_until_ready(
            "http://sandbox.local",
            timeout_s=0.35,
            initial_delay_s=0.1,
            max_delay_s=0.5,
            backoff_factor=2.0,
            probe=always_false,
            clock=lambda: now_t,
            sleep=fake_sleep,
        )
    assert sum(sleeps) == pytest.approx(0.35)

    with pytest.raises(ValueError, match="timeout_s"):
        await wait_until_ready(
            "http://sandbox.local", timeout_s=0.0, probe=always_false
        )
