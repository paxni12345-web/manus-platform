"""Twilio Media Streams adapter with webhook HMAC-SHA1 signature verification."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from collections.abc import Mapping

from packages.realtime.audio.codecs import decode_ulaw, encode_ulaw
from packages.realtime.audio.frames import AudioFrame


class TwilioMediaAdapter:
    """Handles Twilio webhook signature validation and Media Streams mu-law frames."""

    @staticmethod
    def compute_signature(url: str, params: Mapping[str, str], auth_token: str) -> str:
        """Compute Twilio X-Twilio-Signature HMAC-SHA1 base64 digest."""
        payload = url + "".join(f"{k}{params[k]}" for k in sorted(params.keys()))
        mac = hmac.new(
            auth_token.encode("utf-8"),
            payload.encode("utf-8"),
            hashlib.sha1,
        )
        return base64.b64encode(mac.digest()).decode("ascii")

    @classmethod
    def verify_webhook_signature(
        cls,
        url: str,
        params: Mapping[str, str],
        signature: str,
        auth_token: str,
    ) -> bool:
        """Constant-time verification of X-Twilio-Signature."""
        if not signature or not auth_token:
            return False
        expected = cls.compute_signature(url, params, auth_token)
        return hmac.compare_digest(expected, signature)

    @staticmethod
    def decode_media_event(raw_json: str) -> AudioFrame | None:
        """Decode a Twilio 'media' WebSocket JSON message into an 8kHz AudioFrame."""
        event = json.loads(raw_json)
        if event.get("event") != "media":
            return None
        media = event["media"]
        ulaw_bytes = base64.b64decode(media["payload"])
        pcm = decode_ulaw(ulaw_bytes)
        ts_ms = int(media.get("timestamp", 0))
        return AudioFrame(pcm=pcm, sample_rate=8000, channels=1, ts_ms=ts_ms)

    @staticmethod
    def encode_media_event(stream_sid: str, frame: AudioFrame) -> str:
        """Encode an 8kHz mono AudioFrame into a Twilio 'media' JSON string."""
        if frame.sample_rate != 8000 or frame.channels != 1:
            raise ValueError("Twilio Media Streams requires 8kHz mono PCM")
        payload_b64 = base64.b64encode(encode_ulaw(frame.pcm)).decode("ascii")
        return json.dumps(
            {
                "event": "media",
                "streamSid": stream_sid,
                "media": {"payload": payload_b64},
            }
        )
