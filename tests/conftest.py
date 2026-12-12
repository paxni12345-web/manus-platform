"""Central pytest fixtures for unit, security, and integration tests.

Provides workspaces, deterministic env/clock/tokens, test doubles, and lazy
DB/Redis/HTTP fixtures so unit suites collect without optional heavy packages.
"""

from __future__ import annotations

import importlib
from collections.abc import AsyncIterator, Callable, Iterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from packages.config.settings import Settings, clear_settings_cache
from packages.security.audit import InMemoryAuditSink
from packages.security.jwt_tokens import JwtTokenManager

TEST_JWT_SECRET = "test-jwt-secret-key-at-least-32-bytes-long!"
TEST_URL_SIGNING_SECRET = "test-url-hmac-secret-at-least-32-bytes!"
TEST_API_KEY_PEPPER = "test-api-key-pepper-at-least-32-bytes!"

_DEFAULT_TEST_ENV: dict[str, str] = {
    "APP_ENV": "test",
    "DATABASE_URL": "sqlite+aiosqlite:///:memory:",
    "REDIS_URL": "redis://localhost:6379/15",
    "S3_ENDPOINT": "http://localhost:9000",
    "S3_BUCKET": "manus-test",
    "S3_ACCESS_KEY_ID": "test-minio-access",
    "S3_SECRET_ACCESS_KEY": "test-minio-secret-key",
    "JWT_SECRET": TEST_JWT_SECRET,
    "SANDBOX_TOKEN_SECRET": "test-sandbox-token-secret-32-bytes!",
    "SEARXNG_URL": "http://localhost:8080",
    "DEFAULT_LOCALE": "th",
}


@dataclass
class FakeClock:
    """Deterministic controllable clock returning integer Unix timestamps."""

    current: int = 1_700_000_000

    def now(self) -> int:
        """Return current deterministic Unix timestamp in seconds."""
        return self.current

    def advance(self, seconds: int) -> int:
        """Advance clock by `seconds` and return updated timestamp."""
        self.current += seconds
        return self.current


@dataclass(frozen=True)
class TestUser:
    """Deterministic test user identity for auth and API tests."""

    id: str = "usr_01TESTUSER00000000000001"
    email: str = "tester@example.com"
    name: str = "Test User"
    locale: str = "th"
    role: str = "member"


class FakeLLMClient:
    """Deterministic scripted LLM client for unit tests without API calls."""

    def __init__(self, responses: Sequence[dict[str, Any]] = ()) -> None:
        self._responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    async def complete(self, **kwargs: Any) -> dict[str, Any]:
        """Record call args and pop next scripted response or default reply."""
        self.calls.append(dict(kwargs))
        default = {"content": "Mock response", "tool_calls": []}
        return self._responses.pop(0) if self._responses else default


class FakeSandbox:
    """Workspace-scoped fake sandbox helper for isolated unit tests."""

    def __init__(self, workspace: Path) -> None:
        self.workspace = workspace
        self.commands: list[str] = []

    def write_file(self, rel_path: str, content: str) -> Path:
        """Write text file under the isolated workspace directory."""
        target = (self.workspace / rel_path).resolve()
        target.relative_to(self.workspace.resolve())
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return target

    def read_file(self, rel_path: str) -> str:
        """Read text file from the isolated workspace directory."""
        target = (self.workspace / rel_path).resolve()
        target.relative_to(self.workspace.resolve())
        return target.read_text(encoding="utf-8")

    async def exec_command(self, command: str) -> dict[str, Any]:
        """Record shell execution call deterministically."""
        self.commands.append(command)
        return {"exit_code": 0, "stdout": f"executed: {command}", "stderr": ""}


@pytest.fixture
def tmp_workspace(tmp_path: Path) -> Path:
    """Provide an isolated temporary workspace root directory."""
    ws = tmp_path / "workspace"
    ws.mkdir(parents=True, exist_ok=True)
    return ws


@pytest.fixture
def fake_clock() -> FakeClock:
    """Provide deterministic controllable Unix clock."""
    return FakeClock()


@pytest.fixture
def deterministic_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, str]]:
    """Override env vars deterministically and clear Settings cache."""
    clear_settings_cache()
    for key, value in _DEFAULT_TEST_ENV.items():
        monkeypatch.setenv(key, value)
    yield dict(_DEFAULT_TEST_ENV)
    clear_settings_cache()


@pytest.fixture
def test_settings(deterministic_env: dict[str, str]) -> Settings:
    """Return isolated `Settings` populated from deterministic env."""
    return Settings(_env_file=None)  # type: ignore[call-arg]


@pytest.fixture
def test_user() -> TestUser:
    """Return deterministic non-privileged test user fixture."""
    return TestUser()


@pytest.fixture
def jwt_manager() -> JwtTokenManager:
    """Return `JwtTokenManager` configured with deterministic keys."""
    return JwtTokenManager(
        keys={"k1": TEST_JWT_SECRET, "k0": "previous-rotation-secret-32-bytes!!"},
        active_kid="k1",
    )


@pytest.fixture
def auth_headers(
    jwt_manager: JwtTokenManager, test_user: TestUser, fake_clock: FakeClock
) -> dict[str, str]:
    """Return Bearer Authorization header minted for `test_user`."""
    token = jwt_manager.create_access_token(
        test_user.id,
        extra_claims={"email": test_user.email, "role": test_user.role},
        now=fake_clock.now(),
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def hmac_secret() -> str:
    """Return deterministic HMAC secret for signed URL tests."""
    return TEST_URL_SIGNING_SECRET


@pytest.fixture
def api_key_pepper() -> str:
    """Return deterministic pepper for API key hashing tests."""
    return TEST_API_KEY_PEPPER


@pytest.fixture
def in_memory_audit_sink() -> InMemoryAuditSink:
    """Provide fresh in-memory `AuditSink` recorder."""
    return InMemoryAuditSink()


@pytest.fixture
def fake_llm() -> FakeLLMClient:
    """Provide scripted fake LLM client."""
    return FakeLLMClient()


@pytest.fixture
def fake_sandbox(tmp_workspace: Path) -> FakeSandbox:
    """Provide workspace-backed fake sandbox helper."""
    return FakeSandbox(tmp_workspace)


@pytest.fixture
def fake_object_store() -> dict[str, bytes]:
    """Provide in-memory MinIO/S3 object store stand-in."""
    return {}


@pytest.fixture
def async_client_factory() -> Callable[[Any], Any]:
    """Return lazy `httpx.AsyncClient` ASGI helper without eager import."""
    httpx = pytest.importorskip("httpx")

    @asynccontextmanager
    async def _open_client(
        app: Any, *, base_url: str = "http://testserver"
    ) -> AsyncIterator[Any]:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=base_url
        ) as client:
            yield client

    return _open_client


@pytest.fixture
async def db_session() -> AsyncIterator[Any]:
    """Provide lazy async SQLite session rolled back on teardown."""
    pytest.importorskip("aiosqlite")
    sa_async = pytest.importorskip("sqlalchemy.ext.asyncio")
    db_mod = importlib.import_module("packages.db")
    engine = sa_async.create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(db_mod.Base.metadata.create_all)
    factory = sa_async.async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        tx = await session.begin()
        try:
            yield session
        finally:
            await tx.rollback()
    await engine.dispose()


@pytest.fixture
async def fake_redis() -> AsyncIterator[Any]:
    """Provide lazy async `fakeredis` client isolated per test."""
    client = pytest.importorskip("fakeredis.aioredis").FakeRedis(decode_responses=True)
    try:
        yield client
    finally:
        await client.aclose()


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Automatically apply `unit` marker to all tests collected under `tests/`."""
    for item in items:
        if "tests/" in item.path.as_posix():
            item.add_marker(pytest.mark.unit)
