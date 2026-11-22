"""Offline unit tests for BatchClient using respx."""

from __future__ import annotations

import json

import httpx
import respx

from packages.contracts.llm import LLMMessage, LLMRequest, LLMRole, TextBlock
from packages.llm.batch.batch_client import BatchClient, BatchItem, BatchStatus


def _req(text: str) -> LLMRequest:
    return LLMRequest(
        model="gpt-4o-mini",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text=text)])],
    )


@respx.mock
async def test_batch_submit_and_correlate_by_custom_id() -> None:
    out_lines = "\n".join(
        [
            json.dumps(
                {
                    "custom_id": "item-2",
                    "response": {
                        "body": {
                            "model": "gpt-4o-mini",
                            "choices": [
                                {
                                    "message": {"content": "Answer 2"},
                                    "finish_reason": "stop",
                                }
                            ],
                            "usage": {"prompt_tokens": 5, "completion_tokens": 2},
                        }
                    },
                }
            ),
            json.dumps(
                {
                    "custom_id": "item-1",
                    "response": {
                        "body": {
                            "model": "gpt-4o-mini",
                            "choices": [
                                {
                                    "message": {"content": "Answer 1"},
                                    "finish_reason": "stop",
                                }
                            ],
                            "usage": {"prompt_tokens": 4, "completion_tokens": 2},
                        }
                    },
                }
            ),
        ]
    )
    respx.post("https://api.openai.com/v1/batches").mock(
        return_value=httpx.Response(
            200, json={"id": "batch_123", "status": "validating"}
        )
    )
    respx.get("https://api.openai.com/v1/batches/batch_123").mock(
        return_value=httpx.Response(
            200,
            json={
                "id": "batch_123",
                "status": "completed",
                "output_jsonl": out_lines,
            },
        )
    )

    client = BatchClient(api_key="sk-batch-test")
    items = [BatchItem("item-1", _req("Q1")), BatchItem("item-2", _req("Q2"))]
    batch_id = await client.submit(items)
    assert batch_id == "batch_123"

    res = await client.fetch_results(batch_id)
    assert res.status == BatchStatus.completed
    assert isinstance(res.results_by_id["item-1"].content[0], TextBlock)
    assert res.results_by_id["item-1"].content[0].text == "Answer 1"
    assert isinstance(res.results_by_id["item-2"].content[0], TextBlock)
    assert res.results_by_id["item-2"].content[0].text == "Answer 2"
