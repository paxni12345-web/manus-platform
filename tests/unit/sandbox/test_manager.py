"""Unit tests for SandboxManager concurrency, DB lease persistence, and RPC routing.

Targets: packages/sandbox/manager.py with FakeProvider, SQLite repo, and HTTP.
Invariants: Concurrent get_or_create yields one sandbox; lazy init holds.
"""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from packages.config import Settings
from packages.contracts.sandbox import (
    ExecRequest,
    SandboxInfo,
    SandboxSpec,
    SandboxStatus,
)
from packages.db.repositories.sandbox_repo import SandboxRepository
from packages.sandbox.health import SandboxHealthTimeoutError
from packages.sandbox.manager import SandboxLeaseStore, SandboxManager
from packages.sandbox.providers.base import SandboxProviderError
from packages.sandbox.providers.fake import FakeProvider
from packages.sandbox.tokens import (
    derive_sandbox_auth_secret,
    verify_sandbox_token,
)

pytestmark = pytest.mark.unit


class CountingFakeProvider(FakeProvider):
    """FakeProvider spy tracking create/start/stop/delete invocations cleanly."""

    def __init__(self, settings: Settings, *, create_delay_s: float = 0.0) -> None:
        super().__init__(settings=settings)
        self._delay = create_delay_s
        self.create_calls = 0
        self.start_calls = 0
        self.stop_calls = 0
        self.delete_calls = 0

    async def create(self, task_id: str, spec: SandboxSpec) -> SandboxInfo:
        self.create_calls += 1
        if self._delay > 0:
            await asyncio.sleep(self._delay)
        return await super().create(task_id, spec)

    async def start(self, sandbox_id: str) -> SandboxInfo:
        self.start_calls += 1
        return await super().start(sandbox_id)

    async def stop(self, sandbox_id: str) -> SandboxInfo:
        self.stop_calls += 1
        return await super().stop(sandbox_id)

    async def delete(self, sandbox_id: str) -> None:
        self.delete_calls += 1
        await super().delete(sandbox_id)


async def test_concurrent_get_or_create_creates_single_sandbox(
    test_settings: Settings, db_session: AsyncSession
) -> None:
    """Five concurrent get_or_create calls invoke provider.create once."""
    provider = CountingFakeProvider(test_settings, create_delay_s=0.02)
    repo = SandboxRepository(db_session)
    assert isinstance(repo, SandboxLeaseStore)
    mgr = SandboxManager(provider=provider, settings=test_settings, lease_store=repo)

    try:
        results = await asyncio.gather(
            *(mgr.get_or_create("task_race") for _ in range(5))
        )
        assert provider.create_calls == 1
        assert len({str(item.id) for item in results}) == 1
        persisted = await repo.get_by_task("task_race")
        assert persisted is not None
        assert persisted.id == str(results[0].id)
    finally:
        provider.cleanup_all()


async def test_db_lease_persistence_warm_claim_release_and_destroy(
    test_settings: Settings, db_session: AsyncSession
) -> None:
    """Leases persist across manager instances, resume stopped rows, and clean up."""
    provider = CountingFakeProvider(test_settings)
    repo = SandboxRepository(db_session)
    mgr1 = SandboxManager(provider=provider, settings=test_settings, lease_store=repo)

    try:
        warm = await provider.create(
            "warm_seed", SandboxSpec(image="manus-sandbox:test")
        )
        await repo.create(
            sandbox_id=str(warm.id),
            external_id=warm.external_id,
            provider="fake",
            task_id=None,
            status=SandboxStatus.ready,
            endpoint=warm.endpoint,
        )
        claimed = await mgr1.get_or_create("task_warm")
        assert str(claimed.id) == str(warm.id)
        assert provider.create_calls == 1

        with pytest.raises(SandboxProviderError, match="already has an active sandbox"):
            await mgr1.create("task_warm")

        stopped = await mgr1.release("task_warm", stop=True)
        assert stopped is not None and stopped.status == SandboxStatus.stopped
        assert provider.stop_calls == 1

        # Fresh manager instance recovers lease from DB and restarts stopped backend.
        mgr2 = SandboxManager(
            provider=provider, settings=test_settings, lease_store=repo
        )
        resumed = await mgr2.get_or_create("task_warm")
        assert str(resumed.id) == str(warm.id)
        assert provider.start_calls == 1
        assert provider.create_calls == 1

        assert await mgr2.destroy("task_warm") is True
        assert await mgr2.get("task_warm") is None
        assert provider.delete_calls == 1
        assert await mgr2.destroy("task_warm") is False
    finally:
        provider.cleanup_all()


async def test_lazy_exec_file_and_browser_operations(test_settings: Settings) -> None:
    """exec, read_file, write_file, and browser lazily provision sandbox."""
    seen_rpc: list[tuple[str, str, str]] = []
    secret = test_settings.sandbox.token_secret
    secret_str = secret.get_secret_value() if secret else ""

    def transport_handler(request: httpx.Request) -> httpx.Response:
        auth = request.headers.get("Authorization", "")
        token = auth.removeprefix("Bearer ").strip()
        suffix = "/" + request.url.path.split("/", 2)[-1]
        # Every ToolServer call carries a valid sandbox-bound token.
        seen_rpc.append((request.method, suffix, token))
        if suffix == "/shell/exec":
            return httpx.Response(200, json={"exit_code": 0, "stdout": "via-http"})
        if suffix == "/files" and request.method == "PUT":
            return httpx.Response(200, json={"written": True})
        if suffix == "/files" and request.method == "GET":
            return httpx.Response(200, json={"path": "a.txt", "content": "hi"})
        if suffix == "/browser/navigate":
            return httpx.Response(200, json={"url": json.loads(request.content)["url"]})
        if suffix == "/browser/screenshot":
            return httpx.Response(200, json={"png_base64": "AAAA"})
        return httpx.Response(200, json={"ok": True})

    provider = CountingFakeProvider(test_settings)
    mgr = SandboxManager(
        provider=provider,
        settings=test_settings,
        client_transport=httpx.MockTransport(transport_handler),
    )

    try:
        # Manager with FakeProvider default exec runs via FakeProvider.
        direct_mgr = SandboxManager(provider=provider, settings=test_settings)
        res_direct = await direct_mgr.exec("t_direct", ExecRequest(command="printf ok"))
        assert res_direct.stdout == "ok"

        info = await mgr.get_or_create("t_http")
        ex = await mgr.exec("t_http", ExecRequest(command="echo http"))
        assert ex.stdout == "via-http"
        wr = await mgr.write_file("t_http", "a.txt", "hi")
        rd = await mgr.read_file("t_http", "a.txt")
        nav = await mgr.browser("t_http", "navigate", {"url": "https://example.com"})
        shot = await mgr.browser("t_http", "screenshot")
        assert wr["written"] is True and rd["content"] == "hi"
        assert nav["url"] == "https://example.com" and shot["png_base64"] == "AAAA"

        derived = derive_sandbox_auth_secret(str(info.id), master_secret=secret_str)
        claims = verify_sandbox_token(
            seen_rpc[0][2], sandbox_id=str(info.id), task_id="t_http", secret=derived
        )
        assert claims.task_id == "t_http"
        assert [p[:2] for p in seen_rpc] == [
            ("POST", "/shell/exec"),
            ("PUT", "/files"),
            ("GET", "/files"),
            ("POST", "/browser/navigate"),
            ("GET", "/browser/screenshot"),
        ]

        with pytest.raises(SandboxProviderError, match="Unsupported browser action"):
            await mgr.browser("t_http", "drop_table")
        await mgr.destroy("t_http")
        await direct_mgr.destroy("t_direct")
    finally:
        provider.cleanup_all()


async def test_health_failure_cleans_up_newly_created_sandbox(
    test_settings: Settings,
) -> None:
    """Readiness probe failure deletes freshly created sandbox instead of leaking."""
    provider = CountingFakeProvider(test_settings)

    async def fail_probe() -> bool:
        raise SandboxHealthTimeoutError("boom")

    mgr = SandboxManager(
        provider=provider,
        settings=test_settings,
        readiness_probe=fail_probe,
        ready_timeout_s=0.1,
    )
    try:
        with pytest.raises(SandboxHealthTimeoutError, match="boom"):
            await mgr.get_or_create("task_fail")
        assert provider.create_calls == 1
        assert provider.delete_calls == 1
        assert await mgr.get("task_fail") is None
    finally:
        provider.cleanup_all()
