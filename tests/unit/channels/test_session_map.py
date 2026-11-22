"""Unit tests for SessionMap."""

from __future__ import annotations

from packages.channels.session_map import SessionMap
from packages.contracts.channels import ChannelKind


def test_session_map_continues_same_task_and_resets_on_new() -> None:
    smap = SessionMap()
    smap.bind(ChannelKind.web_widget, "thread_1", "task_abc")
    assert smap.get_task(ChannelKind.web_widget, "thread_1") == "task_abc"
    assert smap.get_thread("task_abc") == (ChannelKind.web_widget, "thread_1")

    old = smap.reset_thread(ChannelKind.web_widget, "thread_1")
    assert old == "task_abc"
    assert smap.get_task(ChannelKind.web_widget, "thread_1") is None
