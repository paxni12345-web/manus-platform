"""LINE Flex Message builder and schema/size validator with Thai wrap support."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Final

from packages.thai.nlp.line_breaks import wrap_thai_lines

MAX_ALT_TEXT_LEN: Final[int] = 400
MAX_CAROUSEL_BUBBLES: Final[int] = 12
MAX_FLEX_JSON_BYTES: Final[int] = 50_000


@dataclass(frozen=True, slots=True)
class FlexValidationResult:
    """Validation outcome for a LINE Flex Message payload."""

    valid: bool
    errors: tuple[str, ...] = ()
    byte_size: int = 0


def _wrap_text(text: str, max_chars: int = 36) -> str:
    lines = wrap_thai_lines(text, max_width=max_chars)
    return "\n".join(lines) if lines else text


def build_flex_bubble(
    title: str,
    body_lines: Sequence[str],
    *,
    subtitle: str | None = None,
    footer_actions: Sequence[dict[str, Any]] = (),
    wrap_width: int = 36,
) -> dict[str, Any]:
    """Build a LINE Flex Bubble container with Thai-aware line wrapping."""
    body_contents: list[dict[str, Any]] = [
        {
            "type": "text",
            "text": _wrap_text(title, wrap_width),
            "weight": "bold",
            "size": "lg",
            "wrap": True,
        }
    ]
    if subtitle:
        body_contents.append(
            {
                "type": "text",
                "text": _wrap_text(subtitle, wrap_width),
                "size": "sm",
                "color": "#666666",
                "wrap": True,
            }
        )
    for line in body_lines:
        body_contents.append(
            {
                "type": "text",
                "text": _wrap_text(line, wrap_width),
                "size": "sm",
                "wrap": True,
            }
        )

    bubble: dict[str, Any] = {
        "type": "bubble",
        "body": {
            "type": "box",
            "layout": "vertical",
            "spacing": "sm",
            "contents": body_contents,
        },
    }
    if footer_actions:
        bubble["footer"] = {
            "type": "box",
            "layout": "horizontal",
            "spacing": "sm",
            "contents": list(footer_actions),
        }
    return bubble


def build_flex_carousel(bubbles: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Build a LINE Flex Carousel container capped at 12 bubbles."""
    if not bubbles:
        raise ValueError("Carousel must contain at least one bubble")
    if len(bubbles) > MAX_CAROUSEL_BUBBLES:
        raise ValueError(f"Carousel exceeds max {MAX_CAROUSEL_BUBBLES} bubbles")
    return {"type": "carousel", "contents": list(bubbles)}


def build_flex_message(
    alt_text: str,
    contents: dict[str, Any],
) -> dict[str, Any]:
    """Wrap a Flex bubble or carousel into a LINE Flex Message envelope."""
    safe_alt = alt_text.strip()[:MAX_ALT_TEXT_LEN] or "แจ้งเตือน"
    return {
        "type": "flex",
        "altText": safe_alt,
        "contents": contents,
    }


def validate_flex_payload(message: dict[str, Any]) -> FlexValidationResult:
    """Validate LINE Flex Message structure, bubble count, and 50KB byte limit."""
    errors: list[str] = []
    if message.get("type") != "flex":
        errors.append("type must be 'flex'")
    alt_text = message.get("altText")
    if not isinstance(alt_text, str) or not alt_text.strip():
        errors.append("altText must be a non-empty string")
    elif len(alt_text) > MAX_ALT_TEXT_LEN:
        errors.append(f"altText exceeds {MAX_ALT_TEXT_LEN} characters")

    contents = message.get("contents")
    if not isinstance(contents, dict):
        errors.append("contents must be a dict")
    else:
        ctype = contents.get("type")
        if ctype == "bubble":
            if "body" not in contents:
                errors.append("bubble must contain 'body'")
        elif ctype == "carousel":
            items = contents.get("contents", [])
            if not isinstance(items, list) or not (
                1 <= len(items) <= MAX_CAROUSEL_BUBBLES
            ):
                errors.append("carousel must contain 1..12 bubbles")
        else:
            errors.append("contents.type must be 'bubble' or 'carousel'")

    encoded = json.dumps(message, ensure_ascii=False).encode("utf-8")
    if len(encoded) > MAX_FLEX_JSON_BYTES:
        errors.append(f"payload exceeds {MAX_FLEX_JSON_BYTES} bytes")

    return FlexValidationResult(
        valid=len(errors) == 0,
        errors=tuple(errors),
        byte_size=len(encoded),
    )


__all__ = [
    "FlexValidationResult",
    "MAX_ALT_TEXT_LEN",
    "MAX_CAROUSEL_BUBBLES",
    "MAX_FLEX_JSON_BYTES",
    "build_flex_bubble",
    "build_flex_carousel",
    "build_flex_message",
    "validate_flex_payload",
]
