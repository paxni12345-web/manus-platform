"""Record live LLM responses into YAML cassettes with automatic secret scrubbing.

Callers: Developer CLI (`python -m scripts.record_cassette`) and ReplayProvider tests.
Constraints: Uses caller API keys strictly via env/flag; scrubs all secrets pre-write.
"""

from __future__ import annotations

import argparse
import hashlib
import http.client
import importlib
import json
import os
import re
import sys
import time
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final
from urllib.parse import urlsplit

import yaml

REDACTED_VALUE: Final[str] = "[REDACTED]"
_PROVIDERS = {
    "anthropic": ("ANTHROPIC_API_KEY", "https://api.anthropic.com"),
    "gemini": ("GEMINI_API_KEY", "https://generativelanguage.googleapis.com"),
    "openai-compat": ("OPENAI_API_KEY", "https://api.openai.com/v1"),
}
DEFAULT_API_KEY_ENV: Final[dict[str, str]] = {k: v[0] for k, v in _PROVIDERS.items()}
_SENSITIVE_KEYS = frozenset(
    "authorization proxy-authorization x-api-key x-goog-api-key api_key apikey "
    "access_token refresh_token client_secret secret password token".split()
)
_KNOWN_ENV_VARS = tuple(
    "ANTHROPIC_API_KEY GEMINI_API_KEY OPENAI_API_KEY JWT_SECRET BILLING_WEBHOOK_SECRET "
    "SEARXNG_SECRET_KEY SANDBOX_TOKEN_SECRET S3_SECRET_ACCESS_KEY".split()
)
_PEM = (
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]+?-----END [A-Z0-9 ]*PRIVATE KEY-----"
)
_REDACT_PATTERNS = tuple(
    re.compile(p)
    for p in (
        _PEM,
        r"\bsk-ant-[A-Za-z0-9_-]{8,}\b",
        r"\bsk-(?:proj-)?[A-Za-z0-9_-]{16,}\b",
        r"\bAIza[0-9A-Za-z_-]{20,}\b",
        r"\b(?:ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]{16,}\b",
        r"\bAKIA[0-9A-Z]{16}\b",
        r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b",
        r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{8,}",
    )
)
_QUERY_SECRET = re.compile(r"(?i)([?&](?:key|api_key|token|secret|password)=)[^&\s]+")
_URL_PASS = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://[^:\s/@]+:)([^@\s/]+)(@)")


def scrub_text(text: str, *, extra_secrets: Iterable[str] = ()) -> str:
    """Mask API keys, bearer tokens, private keys, and URL passwords in text."""
    try:
        mod = importlib.import_module("packages.security.secret_scrubber")
        fn = getattr(mod, "scrub_secrets", None) or getattr(mod, "scrub_text", None)
        cleaned = str(fn(text)) if callable(fn) else text
    except ImportError:
        cleaned = text
    lits = [s for s in extra_secrets if len(s) >= 6]
    lits += [v for k in _KNOWN_ENV_VARS if len(v := os.environ.get(k, "").strip()) >= 6]
    for item in sorted(set(lits), key=len, reverse=True):
        cleaned = cleaned.replace(item, REDACTED_VALUE)
    for pat in _REDACT_PATTERNS:
        cleaned = pat.sub(REDACTED_VALUE, cleaned)
    cleaned = _QUERY_SECRET.sub(rf"\g<1>{REDACTED_VALUE}", cleaned)
    return _URL_PASS.sub(rf"\g<1>{REDACTED_VALUE}\g<3>", cleaned)


def scrub_secrets(data: Any, *, extra_secrets: Iterable[str] = ()) -> Any:
    """Recursively mask sensitive keys and secret patterns in mappings and lists."""
    ex = tuple(extra_secrets)
    if isinstance(data, str):
        return scrub_text(data, extra_secrets=ex)
    if isinstance(data, Mapping):
        out: dict[str, Any] = {}
        for k, v in data.items():
            ks = str(k)
            hide = ks.lower() in _SENSITIVE_KEYS and v not in (None, "")
            out[ks] = REDACTED_VALUE if hide else scrub_secrets(v, extra_secrets=ex)
        return out
    if isinstance(data, list | tuple):
        return [scrub_secrets(item, extra_secrets=ex) for item in data]
    return data


def compute_request_hash(request_payload: Mapping[str, Any]) -> str:
    """Compute canonical SHA-256 hash matching ReplayProvider cassette lookup."""
    defs: dict[str, Any] = {
        "model": "",
        "system": "",
        "messages": [],
        "tools": [],
        "temperature": 0.0,
    }
    canon = {k: request_payload.get(k, v) for k, v in defs.items()}
    raw = json.dumps(canon, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def build_cassette_entry(
    request: Mapping[str, Any],
    response: Mapping[str, Any],
    provider: str,
    latency_ms: int = 0,
    extra_secrets: Iterable[str] = (),
) -> dict[str, Any]:
    """Construct one scrubbed, hash-indexed cassette entry dictionary."""
    clean_req = scrub_secrets(dict(request), extra_secrets=extra_secrets)
    clean_resp = scrub_secrets(dict(response), extra_secrets=extra_secrets)
    ts = datetime.now(UTC).isoformat()
    return {
        "request_hash": compute_request_hash(clean_req),
        "provider": provider,
        "recorded_at": ts,
        "latency_ms": max(0, int(latency_ms)),
        "request": clean_req,
        "response": clean_resp,
    }


def load_cassette(path: Path) -> dict[str, Any]:
    """Load an existing YAML cassette file, returning empty schema if absent."""
    if not path.is_file():
        return {"version": 1, "entries": []}
    raw = yaml.safe_load(path.read_text("utf-8")) or {}
    if not isinstance(raw, Mapping):
        raise ValueError(f"Cassette {path} must decode to a mapping")
    re_list = raw.get("entries")
    entries = (
        [dict(x) for x in re_list if isinstance(x, Mapping)]
        if isinstance(re_list, list | tuple)
        else []
    )
    return {"version": int(raw.get("version", 1)), "entries": entries}


def save_cassette(
    path: Path,
    entries: Sequence[Mapping[str, Any]],
    *,
    append: bool = True,
    extra_secrets: Iterable[str] = (),
) -> Path:
    """Scrub and persist cassette entries to YAML, replacing matching hashes cleanly."""
    prev: list[Any] = load_cassette(path)["entries"] if append else []
    by_h = {
        str(x["request_hash"]): dict(x)
        for x in prev
        if isinstance(x, Mapping) and "request_hash" in x
    }
    for item in entries:
        sc = scrub_secrets(dict(item), extra_secrets=extra_secrets)
        by_h[str(sc["request_hash"])] = sc
    raw_doc = {"version": 1, "entries": list(by_h.values())}
    clean = scrub_secrets(raw_doc, extra_secrets=extra_secrets)
    path.parent.mkdir(parents=True, exist_ok=True)
    dumped = yaml.safe_dump(clean, allow_unicode=True, sort_keys=False)
    path.write_text(dumped, "utf-8")
    return path


def _post_json(
    url: str, hdrs: Mapping[str, str], payload: Mapping[str, Any], timeout_s: float
) -> dict[str, Any]:
    parts = urlsplit(url)
    if parts.scheme not in {"https", "http"} or not parts.hostname:
        raise ValueError(f"Unsupported HTTP endpoint {url!r}")
    is_https = parts.scheme == "https"
    cls = http.client.HTTPSConnection if is_https else http.client.HTTPConnection
    target = f"{parts.path or '/'}{f'?{parts.query}' if parts.query else ''}"
    conn = cls(parts.hostname, port=parts.port, timeout=timeout_s)
    try:
        conn.request("POST", target, json.dumps(dict(payload)).encode(), dict(hdrs))
        resp = conn.getresponse()
        body = resp.read().decode("utf-8")
        if resp.status >= 400:
            raise RuntimeError(f"HTTP {resp.status}: {body[:240]}")
        return dict(json.loads(body))
    finally:
        conn.close()


def call_live_provider(
    provider: str,
    model: str,
    prompt: str,
    api_key: str,
    *,
    system: str = "",
    max_tokens: int = 1024,
    temperature: float = 0.0,
    base_url: str | None = None,
    timeout_s: float = 60.0,
) -> tuple[dict[str, Any], dict[str, Any], int]:
    """Execute one live LLM HTTP call using user-provided credentials."""
    if provider not in _PROVIDERS:
        raise ValueError(f"Unsupported provider {provider!r}")
    host = (base_url or _PROVIDERS[provider][1]).rstrip("/")
    meta: dict[str, Any] = {
        "model": model,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    req_doc = {
        **meta,
        "system": system,
        "tools": [],
        "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}]}],
    }
    hdrs: dict[str, str] = {"content-type": "application/json"}
    body: dict[str, Any] = dict(meta)
    if provider == "anthropic":
        url = f"{host}/v1/messages"
        hdrs |= {"x-api-key": api_key, "anthropic-version": "2023-06-01"}
        body["messages"] = [{"role": "user", "content": prompt}]
        if system:
            body["system"] = system
    elif provider == "openai-compat":
        url = f"{host}/chat/completions"
        hdrs["authorization"] = f"Bearer {api_key}"
        msgs = [{"role": "system", "content": system}] if system else []
        body["messages"] = msgs + [{"role": "user", "content": prompt}]
    else:
        url = f"{host}/v1beta/models/{model}:generateContent?key={api_key}"
        body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
    t0 = time.perf_counter()
    resp = _post_json(url, hdrs, body, timeout_s)
    return req_doc, resp, int((time.perf_counter() - t0) * 1000)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint to invoke a live provider and write a scrubbed cassette."""
    p = argparse.ArgumentParser(description="Record scrubbed LLM cassettes.")
    add = p.add_argument
    add("--provider", choices=tuple(DEFAULT_API_KEY_ENV), default="anthropic")
    add("--model", default="claude-haiku-4-5")
    add("--prompt", required=True)
    add("--out", type=Path, required=True)
    add("--system", default="")
    add("--api-key-env", default=None)
    add("--base-url", default=None)
    add("--max-tokens", type=int, default=1024)
    add("--temperature", type=float, default=0.0)
    add("--no-append", action="store_true")
    a = p.parse_args(list(argv) if argv is not None else None)
    key_env = a.api_key_env or DEFAULT_API_KEY_ENV[a.provider]
    api_key = os.environ.get(key_env, "").strip()
    if not api_key:
        print(f"error: set {key_env} before recording a live cassette", file=sys.stderr)
        return 2
    try:
        req, resp, ms = call_live_provider(
            a.provider,
            a.model,
            a.prompt,
            api_key,
            system=a.system,
            max_tokens=a.max_tokens,
            temperature=a.temperature,
            base_url=a.base_url,
        )
        ex = (api_key,)
        entry = build_cassette_entry(req, resp, a.provider, ms, ex)
        out = save_cassette(a.out, [entry], append=not a.no_append, extra_secrets=ex)
    except Exception as exc:
        msg = scrub_text(str(exc), extra_secrets=(api_key,))
        print(f"error: recording failed: {msg}", file=sys.stderr)
        return 1
    print(f"recorded entry {entry['request_hash'][:12]} -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
