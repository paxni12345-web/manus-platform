"""Unit tests for bilingual voice command detection."""

from __future__ import annotations

from packages.realtime.voice.commands import detect_voice_command


def test_detect_thai_and_english_voice_commands() -> None:
    assert detect_voice_command("หยุดก่อน") == "stop"
    assert detect_voice_command("Please stop now") == "stop"
    assert detect_voice_command("พูดซ้ำอีกครั้ง") == "repeat"
    assert detect_voice_command("พูดช้าลงหน่อย") == "slower"
    assert detect_voice_command("ยกเลิกงานนี้") == "cancel_task"
    assert detect_voice_command("เล่าเรื่องนี้ต่อเลย") is None
