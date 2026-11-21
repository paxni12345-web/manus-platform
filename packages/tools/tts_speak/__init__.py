"""Export TtsSpeakTool and its schema metadata."""

from __future__ import annotations

from packages.tools.tts_speak.schema import TOOL_SPEC, TtsSpeakArgs
from packages.tools.tts_speak.tool import TtsSpeakTool, split_tts_text

__all__ = ["TOOL_SPEC", "TtsSpeakArgs", "TtsSpeakTool", "split_tts_text"]
