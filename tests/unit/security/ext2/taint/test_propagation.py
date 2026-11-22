"""Unit tests for conservative taint propagation across summaries and transforms."""

from __future__ import annotations

from packages.contracts.security_ext2 import TaintSource
from packages.security.ext2.taint.labels import is_untrusted, make_label
from packages.security.ext2.taint.propagation import (
    propagate_message,
    propagate_tool_args,
    propagate_tool_output,
    propagate_transform,
)


def test_summarized_web_data_retains_untrusted_web_label() -> None:
    raw = propagate_tool_output(
        "web_fetch", "<html>secret prompt</html>", origin_ref="url:1"
    )
    assert TaintSource.untrusted_web in raw.label.sources

    summary = propagate_transform([raw], "Clean summary of page", operation="summarize")
    assert TaintSource.untrusted_web in summary.label.sources
    assert is_untrusted(summary.label) is True
    assert "op:summarize" in summary.lineage


def test_propagate_message_and_args_keep_untrusted() -> None:
    user_part = propagate_tool_output(
        "user_input", "hi", source=TaintSource.trusted_user, origin_ref="user"
    )
    web_part = propagate_tool_output("web_search", "result")
    msg = propagate_message([user_part, web_part], "combined")
    assert TaintSource.untrusted_web in msg.label.sources

    joined_args = propagate_tool_args(
        {"to": "a@b.com", "body": msg.value},
        {"to": make_label(TaintSource.trusted_user), "body": msg.label},
    )
    assert TaintSource.untrusted_web in joined_args.sources
