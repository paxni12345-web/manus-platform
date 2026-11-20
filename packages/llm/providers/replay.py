"""YAML cassette replay provider matching normalized requests by SHA-256 hash.

Callers: ProviderRegistry, evals runner (--mode replay), and regression tests.
Constraints: Computes canonical SHA-256 request hash and raises diff on mismatch.
"""

from __future__ import annotations

import difflib
import hashlib
import json
from collections.abc import AsyncIterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from packages.contracts.common import JsonDict
from packages.contracts.errors import ErrorCode
from packages.contracts.llm import LLMRequest, LLMResponse
from packages.llm.base import ProviderCapabilities, StreamEvent, estimate_request_tokens
from packages.llm.errors import LLMError
from packages.llm.providers.mock import iter_response_stream

_CAPS = ProviderCapabilities(
    supports_tools=True,
    supports_vision=True,
    supports_streaming=True,
    supports_prompt_cache=True,
    supports_thinking=True,
    max_context_tokens=200_000,
)


class CassetteMismatchError(LLMError):
    """Raised when an incoming LLMRequest hash does not match any cassette entry."""

    def __init__(
        self, request_hash: str, *, diff: str = "", source: str | None = None
    ) -> None:
        origin = f" in {source}" if source else ""
        msg = f"Cassette mismatch for request_hash={request_hash[:12]}{origin}"
        info: JsonDict = {"request_hash": request_hash, "source": source or ""}
        if diff:
            info["diff"] = diff
        super().__init__(
            f"{msg}\n{diff}" if diff else msg,
            code=ErrorCode.VALIDATION_ERROR,
            provider="replay",
            details=info,
            retryable=False,
        )


def canonical_request_dict(request: LLMRequest | Mapping[str, Any]) -> JsonDict:
    """Serialize request fields deterministically for canonical hashing and diffs."""
    req = (
        LLMRequest.model_validate(dict(request))
        if isinstance(request, Mapping)
        else request
    )
    return {
        "model": req.model,
        "system": req.system,
        "messages": [m.model_dump(mode="json") for m in req.messages],
        "tools": [t.model_dump(mode="json") for t in req.tools],
        "max_tokens": req.max_tokens,
        "temperature": req.temperature,
        "cache_breakpoints": list(req.cache_breakpoints),
    }


def canonical_request_hash(request: LLMRequest | Mapping[str, Any]) -> str:
    """Return canonical SHA-256 hex digest of an LLMRequest."""
    encoded = json.dumps(
        canonical_request_dict(request),
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def build_cassette_diff(
    expected_request: Mapping[str, Any],
    actual_request: Mapping[str, Any],
    *,
    max_lines: int = 40,
) -> str:
    """Produce a bounded unified diff between recorded and incoming requests."""
    exp = json.dumps(
        dict(expected_request), indent=2, sort_keys=True, ensure_ascii=False
    )
    act = json.dumps(dict(actual_request), indent=2, sort_keys=True, ensure_ascii=False)
    diff = difflib.unified_diff(
        exp.splitlines(),
        act.splitlines(),
        fromfile="cassette_expected",
        tofile="actual_request",
        lineterm="",
    )
    lines = list(diff)
    if len(lines) > max_lines:
        return "\n".join([*lines[:max_lines], "... (diff truncated)"])
    return "\n".join(lines)


@dataclass
class ReplayEntry:
    """Single recorded request/response interaction inside a replay cassette."""

    request_hash: str
    response: LLMResponse | None = None
    request: JsonDict | None = None
    error_code: ErrorCode | None = None
    error_message: str | None = None
    consumed: bool = False


def _coerce_cassette_response(raw_resp: Any, default_model: str) -> LLMResponse | None:
    if isinstance(raw_resp, LLMResponse):
        return raw_resp
    if isinstance(raw_resp, Mapping):
        return LLMResponse.model_validate({"model": default_model, **raw_resp})
    return None


def _parse_entry(item: Mapping[str, Any], default_model: str) -> ReplayEntry:
    raw_req = item.get("request")
    req_dict = dict(raw_req) if isinstance(raw_req, Mapping) else None
    req_hash = item.get("request_hash")
    if not isinstance(req_hash, str) or not req_hash:
        if req_dict is None:
            raise ValueError("Replay entry requires 'request_hash' or 'request'")
        req_hash = canonical_request_hash(req_dict)
    resp = _coerce_cassette_response(item.get("response"), default_model)
    err_code = err_msg = None
    if isinstance((raw_err := item.get("error")), Mapping):
        err_code = ErrorCode(str(raw_err.get("code", ErrorCode.INTERNAL_ERROR.value)))
        err_msg = str(raw_err.get("message", "Recorded LLM cassette error"))
    if resp is None and err_code is None:
        raise ValueError("Replay entry requires either 'response' or 'error'")
    return ReplayEntry(req_hash, resp, req_dict, err_code, err_msg)


def _load_entries_from_yaml(path: Path) -> list[ReplayEntry]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, Mapping):
        raise ValueError(f"Invalid cassette YAML in {path}")
    default_model = str(raw.get("model") or "claude-sonnet-4-6")
    items = raw.get("interactions") or raw.get("entries") or raw.get("responses") or []
    if not isinstance(items, Sequence) or isinstance(items, str):
        raise ValueError(f"Cassette interactions must be a list in {path}")
    return [_parse_entry(item, default_model) for item in items]


class ReplayProvider:
    """Deterministic cassette LLMProvider matching requests via SHA-256 hash."""

    def __init__(
        self,
        entries: Sequence[ReplayEntry] = (),
        *,
        source: str | None = None,
        chunk_size: int = 24,
    ) -> None:
        self._entries = list(entries)
        self._source = source
        self._chunk_size = max(1, chunk_size)

    @classmethod
    def from_yaml(cls, path: Path | str, *, chunk_size: int = 24) -> ReplayProvider:
        """Load recorded request/response pairs from a YAML cassette file."""
        return cls(
            _load_entries_from_yaml(Path(path)), source=str(path), chunk_size=chunk_size
        )

    @classmethod
    def from_directory(
        cls, directory: Path | str, *, chunk_size: int = 24
    ) -> ReplayProvider:
        """Load and merge all *.yaml / *.yml cassettes under directory."""
        root = Path(directory)
        files = sorted([*root.glob("*.yaml"), *root.glob("*.yml")])
        entries = [e for p in files for e in _load_entries_from_yaml(p)]
        return cls(entries, source=str(root), chunk_size=chunk_size)

    @property
    def name(self) -> str:
        """Canonical provider identifier."""
        return "replay"

    @property
    def capabilities(self) -> ProviderCapabilities:
        """Capabilities reported by ReplayProvider."""
        return _CAPS

    def reset(self) -> None:
        """Mark all loaded cassette entries unconsumed for test reuse."""
        for entry in self._entries:
            entry.consumed = False

    async def chat(self, request: LLMRequest) -> LLMResponse:
        """Match canonical request hash against cassette entries and return response."""
        req_hash = canonical_request_hash(request)
        for entry in self._entries:
            if not entry.consumed and entry.request_hash == req_hash:
                entry.consumed = True
                if entry.error_code is not None:
                    raise LLMError(
                        entry.error_message or "Recorded cassette error",
                        code=entry.error_code,
                        provider=self.name,
                        model=request.model,
                    )
                if entry.response is not None:
                    return entry.response
        actual = canonical_request_dict(request)
        unconsumed = (e.request for e in self._entries if not e.consumed and e.request)
        expected = next(unconsumed, None)
        diff = build_cassette_diff(expected, actual) if expected is not None else ""
        raise CassetteMismatchError(req_hash, diff=diff, source=self._source)

    async def stream(self, request: LLMRequest) -> AsyncIterator[StreamEvent]:
        """Replay a matched cassette response as deterministic StreamEvents."""
        response = await self.chat(request)
        async for event in iter_response_stream(response, chunk_size=self._chunk_size):
            yield event

    async def count_tokens(self, request: LLMRequest) -> int:
        """Estimate request tokens deterministically."""
        return estimate_request_tokens(request)


__all__ = [
    "CassetteMismatchError",
    "ReplayEntry",
    "ReplayProvider",
    "build_cassette_diff",
    "canonical_request_dict",
    "canonical_request_hash",
]
