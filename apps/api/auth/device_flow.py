"""OAuth 2.0 Device Authorization Grant (RFC 8628) flow for CLI login.

Callers: apps/api/routers/auth and unit tests.
Constraints: Pure Python + stdlib; bounded TTL; constant-time verification; <130 LOC.
"""

from __future__ import annotations

import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from packages.contracts.errors import AppError, ErrorCode


@dataclass
class DeviceCodeRecord:
    """State for an in-flight CLI device authorization flow."""

    device_code: str
    user_code: str
    expires_at: float
    interval_s: int = 5
    approved_user_id: str | None = None


@dataclass
class DeviceFlowManager:
    """Manages OAuth device code issuance, user approval, and CLI polling."""

    ttl_seconds: int = 600
    _clock: Callable[[], float] = field(default=time.monotonic)
    _by_device: dict[str, DeviceCodeRecord] = field(default_factory=dict)
    _by_user_code: dict[str, str] = field(default_factory=dict)

    def start_flow(self) -> DeviceCodeRecord:
        """Generate a new `device_code` and human-friendly `user_code`."""
        dev = f"dev_{secrets.token_urlsafe(24)}"
        raw = secrets.token_hex(4).upper()
        ucode = f"{raw[:4]}-{raw[4:]}"
        rec = DeviceCodeRecord(
            device_code=dev,
            user_code=ucode,
            expires_at=self._clock() + self.ttl_seconds,
        )
        self._by_device[dev] = rec
        self._by_user_code[ucode] = dev
        return rec

    def approve(self, *, user_code: str, user_id: str) -> DeviceCodeRecord:
        """Mark `user_code` as approved by `user_id`."""
        dev = self._by_user_code.get(user_code.strip().upper())
        if dev is None or dev not in self._by_device:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Invalid user_code")
        rec = self._by_device[dev]
        if self._clock() >= rec.expires_at:
            raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Device code expired")
        rec.approved_user_id = user_id
        return rec

    def poll(self, device_code: str) -> str | None:
        """Return approved user_id if approved, None if pending, or raise."""
        rec = self._by_device.get(device_code)
        if rec is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Unknown device_code")
        if self._clock() >= rec.expires_at:
            raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Device code expired")
        if rec.approved_user_id is None:
            return None
        uid = rec.approved_user_id
        self._by_device.pop(device_code, None)
        self._by_user_code.pop(rec.user_code, None)
        return uid
