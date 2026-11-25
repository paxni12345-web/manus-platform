"""DTMF tone digit detection, validation, and emission."""

from __future__ import annotations

from collections.abc import Sequence

VALID_DTMF_DIGITS: frozenset[str] = frozenset("0123456789*#ABCD")


class DtmfHandler:
    """Collects and validates DTMF digits for IVR and telephony flows."""

    def __init__(self) -> None:
        self._buffer: list[str] = []

    def receive_digit(self, digit: str) -> str:
        """Validate and append an incoming DTMF digit."""
        cleaned = digit.strip().upper()
        if len(cleaned) != 1 or cleaned not in VALID_DTMF_DIGITS:
            raise ValueError(f"Invalid DTMF digit: {digit!r}")
        self._buffer.append(cleaned)
        return cleaned

    def send_digits(self, digits: Sequence[str]) -> str:
        """Validate and format a sequence of outbound DTMF digits."""
        out: list[str] = []
        for ch in digits:
            cleaned = ch.strip().upper()
            if cleaned not in VALID_DTMF_DIGITS:
                raise ValueError(f"Invalid DTMF digit: {ch!r}")
            out.append(cleaned)
        return "".join(out)

    def collected(self) -> str:
        """Return all collected DTMF digits so far."""
        return "".join(self._buffer)

    def clear(self) -> None:
        """Clear collected DTMF buffer."""
        self._buffer.clear()
