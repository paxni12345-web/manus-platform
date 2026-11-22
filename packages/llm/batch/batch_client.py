"""Async batch API client correlating bulk LLM results by custom_id.

Callers: Eval runners, batch_scheduler, and unit tests.
Constraints: Never logs API keys; maps HTTP errors via packages/llm/errors.py.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

import httpx

from packages.contracts.llm import LLMRequest, LLMResponse
from packages.llm.base import unwrap_secret
from packages.llm.errors import map_http_status_error, map_provider_error
from packages.llm.providers_ext import build_chat_payload
from packages.llm.response_parser import parse_openai_response


class BatchStatus(StrEnum):
    """Lifecycle status of an asynchronous LLM batch job."""

    validating = "validating"
    in_progress = "in_progress"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


@dataclass(frozen=True, slots=True)
class BatchItem:
    """Single request item inside a batch submission."""

    custom_id: str
    request: LLMRequest


@dataclass(frozen=True, slots=True)
class BatchJobResult:
    """Correlated batch job results keyed by custom_id."""

    batch_id: str
    status: BatchStatus
    results_by_id: dict[str, LLMResponse]
    errors_by_id: dict[str, str]


class BatchClient:
    """Submits and collects OpenAI-compatible batch jobs with custom_id correlation."""

    def __init__(
        self,
        *,
        base_url: str = "https://api.openai.com/v1",
        api_key: Any = None,
        provider_name: str = "openai-batch",
        timeout_seconds: float = 60.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = unwrap_secret(api_key)
        self._provider_name = provider_name
        self._timeout_seconds = timeout_seconds
        self._http_client = http_client

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    def build_jsonl(self, items: Sequence[BatchItem]) -> str:
        """Serialize BatchItems into OpenAI-compatible JSONL lines."""
        seen: set[str] = set()
        lines: list[str] = []
        for item in items:
            if item.custom_id in seen:
                raise ValueError(f"Duplicate custom_id in batch: {item.custom_id!r}")
            seen.add(item.custom_id)
            body = build_chat_payload(
                item.request, default_model=item.request.model, stream=False
            )
            record = {
                "custom_id": item.custom_id,
                "method": "POST",
                "url": "/v1/chat/completions",
                "body": body,
            }
            lines.append(json.dumps(record, ensure_ascii=False))
        return "\n".join(lines)

    async def _request_json(
        self, method: str, path: str, *, json_body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        url = f"{self._base_url}{path}"
        headers = self._headers()
        try:
            if self._http_client is not None:
                resp = await self._http_client.request(
                    method, url, json=json_body, headers=headers
                )
            else:
                async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
                    resp = await client.request(
                        method, url, json=json_body, headers=headers
                    )
        except Exception as exc:
            raise map_provider_error(exc, provider=self._provider_name) from exc

        if resp.status_code >= 400:
            raise map_http_status_error(
                resp.status_code,
                resp.text or f"HTTP {resp.status_code}",
                provider=self._provider_name,
                headers=resp.headers,
            )
        data: dict[str, Any] = resp.json()
        return data

    async def submit(
        self,
        items: Sequence[BatchItem],
        *,
        completion_window: str = "24h",
    ) -> str:
        """Submit a batch of requests and return the remote batch_id."""
        if not items:
            raise ValueError("Cannot submit an empty batch")
        jsonl = self.build_jsonl(items)
        payload = {
            "completion_window": completion_window,
            "requests_jsonl": jsonl,
        }
        data = await self._request_json("POST", "/batches", json_body=payload)
        return str(data["id"])

    def parse_output_lines(
        self,
        lines: Sequence[str] | str,
        *,
        expected_models: dict[str, str] | None = None,
    ) -> tuple[dict[str, LLMResponse], dict[str, str]]:
        """Parse JSONL batch output lines and correlate responses by custom_id."""
        raw_lines = lines.splitlines() if isinstance(lines, str) else list(lines)
        results: dict[str, LLMResponse] = {}
        errors: dict[str, str] = {}
        models = expected_models or {}

        for line in raw_lines:
            stripped = line.strip()
            if not stripped:
                continue
            row: dict[str, Any] = json.loads(stripped)
            cid = str(row["custom_id"])
            if row.get("error"):
                err = row["error"]
                errors[cid] = str(
                    err.get("message", err) if isinstance(err, dict) else err
                )
                continue
            resp_wrap = row.get("response") or {}
            body = resp_wrap.get("body") if isinstance(resp_wrap, dict) else None
            if not isinstance(body, dict):
                errors[cid] = "Missing response body"
                continue
            fallback_model = str(body.get("model") or models.get(cid, "unknown"))
            results[cid] = parse_openai_response(body, model=fallback_model)
        return results, errors

    async def fetch_results(
        self,
        batch_id: str,
        *,
        expected_models: dict[str, str] | None = None,
    ) -> BatchJobResult:
        """Fetch batch status and correlated results for batch_id."""
        meta = await self._request_json("GET", f"/batches/{batch_id}")
        status = BatchStatus(str(meta.get("status", "in_progress")))
        if status != BatchStatus.completed:
            return BatchJobResult(
                batch_id=batch_id,
                status=status,
                results_by_id={},
                errors_by_id={},
            )
        output_text = str(meta.get("output_jsonl", ""))
        results, errors = self.parse_output_lines(
            output_text, expected_models=expected_models
        )
        return BatchJobResult(
            batch_id=batch_id,
            status=status,
            results_by_id=results,
            errors_by_id=errors,
        )


__all__ = ["BatchClient", "BatchItem", "BatchJobResult", "BatchStatus"]
