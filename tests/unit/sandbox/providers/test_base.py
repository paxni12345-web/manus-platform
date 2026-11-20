"""Unit tests for SandboxProvider protocol, registry, and FakeProvider backend.

Targets: packages/sandbox/providers/__init__.py, base.py, and fake.py.
Invariants: Protocol compliance, workspace isolation, and factory dispatch work.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.config import Settings
from packages.contracts.sandbox import (
    ExecRequest,
    ExecResult,
    SandboxSpec,
    SandboxStatus,
)
from packages.sandbox.providers import (
    _CUSTOM_PROVIDERS,  # noqa: PLC2701
    FakeProvider,
    SandboxProvider,
    SandboxProviderError,
    create_provider,
    get_provider,
    register_provider,
)

pytestmark = pytest.mark.unit


async def test_fake_provider_full_lifecycle_and_workspace_isolation(
    test_settings: Settings,
) -> None:
    """FakeProvider implements SandboxProvider lifecycle, exec_raw, and temp workdir."""
    provider = FakeProvider(settings=test_settings)
    assert isinstance(provider, SandboxProvider)
    spec = SandboxSpec(image="manus-sandbox:test")

    try:
        info = await provider.create("task_01", spec)
        assert info.provider == "fake"
        assert info.status == SandboxStatus.ready
        sid = str(info.id)
        assert await provider.get_endpoint(sid) == info.endpoint
        workdir = provider.get_workdir(sid)
        assert workdir is not None and workdir.is_dir()

        listed = await provider.list()
        assert [str(item.id) for item in listed] == [sid]

        res = await provider.exec_raw(sid, ExecRequest(command="printf 'hello'"))
        assert res.exit_code == 0
        assert res.stdout == "hello"

        stopped = await provider.stop(sid)
        assert stopped.status == SandboxStatus.stopped
        assert await provider.get_endpoint(sid) is None
        with pytest.raises(SandboxProviderError, match="not ready"):
            await provider.exec_raw(sid, ExecRequest(command="echo nope"))

        started = await provider.start(sid)
        assert started.status == SandboxStatus.ready

        await provider.delete(sid)
        assert not workdir.exists()
        with pytest.raises(SandboxProviderError, match="Fake sandbox not found"):
            provider.get_workdir(sid)
        with pytest.raises(SandboxProviderError, match="Fake sandbox not found"):
            await provider.get_endpoint(sid)
    finally:
        provider.cleanup_all()


async def test_fake_provider_exec_handler_override(test_settings: Settings) -> None:
    """FakeProvider delegates to custom exec_handler when configured."""
    seen: list[tuple[str, bool]] = []

    def handler(sandbox_id: str, req: ExecRequest, workdir: Path) -> ExecResult:
        seen.append((f"{sandbox_id}:{req.command}", workdir.is_dir()))
        return ExecResult(exit_code=0, stdout="mocked-out")

    provider = FakeProvider(settings=test_settings, exec_handler=handler)
    try:
        info = await provider.create("task_02", SandboxSpec(image="img:latest"))
        out = await provider.exec_raw(str(info.id), ExecRequest(command="ls -la"))
        assert out.stdout == "mocked-out"
        assert seen == [(f"{info.id}:ls -la", True)]
    finally:
        provider.cleanup_all()


async def test_fake_provider_missing_sandbox_raises(test_settings: Settings) -> None:
    """Operations against unknown sandbox IDs raise SandboxProviderError."""
    provider = FakeProvider(settings=test_settings)
    with pytest.raises(SandboxProviderError, match="Fake sandbox not found"):
        await provider.start("missing-id")
    with pytest.raises(SandboxProviderError, match="Fake sandbox not found"):
        await provider.stop("missing-id")
    with pytest.raises(SandboxProviderError, match="Fake sandbox not found"):
        await provider.delete("missing-id")


def test_provider_factory_registration_and_lazy_builtins(
    test_settings: Settings,
) -> None:
    """create_provider and get_provider resolve configured backends without cycles."""
    settings = test_settings
    assert isinstance(create_provider("fake", settings=settings), FakeProvider)

    with pytest.raises(SandboxProviderError, match="Unsupported sandbox provider"):
        create_provider("nonexistent", settings=settings)

    with pytest.raises(ValueError, match="must not be empty"):
        register_provider("   ", lambda cfg: FakeProvider(cfg))

    custom = FakeProvider(settings)
    register_provider("custom_fake", lambda _cfg: custom)
    try:
        resolved = create_provider("CUSTOM_FAKE", settings=settings)
        assert resolved is custom
        # get_provider respects configured default without requiring live Docker daemon.
        docker_backend = get_provider(settings=settings)
        assert isinstance(docker_backend, SandboxProvider)
    finally:
        _CUSTOM_PROVIDERS.pop("custom_fake", None)
