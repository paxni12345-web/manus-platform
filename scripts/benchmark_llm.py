"""Benchmark LLM latency and Decimal USD cost per model per agent role.

Callers: Routing optimization workflow (`python -m scripts.benchmark_llm`).
Constraints: Uses Decimal token pricing; works offline with --mock or live with --live.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib
import json
import os
import statistics
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any, Final

import yaml

DEFAULT_CATALOG_PATH: Final[Path] = Path("packages/config/model_catalog.yaml")
_ONE_MILLION: Final[Decimal] = Decimal("1000000")
_USD_Q: Final[Decimal] = Decimal("0.000001")
DEFAULT_ROLE_PROMPTS: Final[dict[str, str]] = {
    "planner": "Break a CSV analysis and chart task into 4 concise todo steps.",
    "executor": "Write a Python command to inspect headers and null counts.",
    "summarizer": "Summarize a 12-step research trace into 3 executive bullets.",
    "judge": "Verify whether the summary answers the user goal with exact facts.",
}


@dataclass(frozen=True, slots=True)
class CatalogModel:
    """Normalized catalog entry for latency and Decimal cost benchmarking."""

    id: str
    provider: str
    price_in_per_mtok: Decimal
    price_out_per_mtok: Decimal
    role_tags: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ProbeSample:
    """Measured outcome of one model/role benchmark invocation."""

    ok: bool
    latency_ms: float
    tokens_in: int
    tokens_out: int
    error: str | None = None


@dataclass(frozen=True, slots=True)
class ModelRoleResult:
    """Aggregated latency percentiles and Decimal cost metrics per (role, model)."""

    role: str
    model_id: str
    provider: str
    runs: int
    ok_runs: int
    error_runs: int
    mean_ms: float
    p50_ms: float
    p95_ms: float
    avg_tokens_in: float
    avg_tokens_out: float
    avg_cost_usd: Decimal
    total_cost_usd: Decimal

    def to_dict(self) -> dict[str, Any]:
        """Serialize benchmark metrics with Decimal costs formatted cleanly."""
        d = asdict(self)
        return d | {
            "avg_cost_usd": str(self.avg_cost_usd),
            "total_cost_usd": str(self.total_cost_usd),
        }


ProbeRunner = Callable[[CatalogModel, str, str], Awaitable[ProbeSample]]


def load_catalog_models(catalog_path: Path | None = None) -> list[CatalogModel]:
    """Load catalog models lazily via packages.config or direct YAML fallback."""
    target = catalog_path or DEFAULT_CATALOG_PATH
    try:
        mc = importlib.import_module("packages.config.model_catalog")
        items: Any = mc.load_model_catalog(catalog_path).list_models()
    except Exception:
        items = (yaml.safe_load(target.read_text("utf-8")) or {}).get("models", [])
    res: list[CatalogModel] = []
    for raw in items:
        d = raw if isinstance(raw, Mapping) else raw.model_dump()
        prov_s = str(getattr(d["provider"], "value", d["provider"]))
        tags = tuple(str(getattr(r, "value", r)) for r in d.get("role_tags", ()))
        pi, po = (
            Decimal(str(d["price_in_per_mtok"])),
            Decimal(str(d["price_out_per_mtok"])),
        )
        res.append(CatalogModel(str(d["id"]), prov_s, pi, po, tags))
    return res


def compute_cost_usd(
    model: CatalogModel, *, tokens_in: int, tokens_out: int
) -> Decimal:
    """Compute exact 6-decimal-place USD cost from token counts and rates."""
    c_in = Decimal(tokens_in) * model.price_in_per_mtok
    c_out = Decimal(tokens_out) * model.price_out_per_mtok
    return ((c_in + c_out) / _ONE_MILLION).quantize(_USD_Q, rounding=ROUND_HALF_UP)


def percentile_ms(samples: Sequence[float], pct: float) -> float:
    """Compute linear-interpolated percentile in milliseconds."""
    if not samples:
        return 0.0
    ordered = sorted(samples)
    if len(ordered) == 1:
        return round(ordered[0], 2)
    rank = (pct / 100.0) * (len(ordered) - 1)
    lo, hi = int(rank), min(int(rank) + 1, len(ordered) - 1)
    return round(ordered[lo] + (ordered[hi] - ordered[lo]) * (rank - lo), 2)


async def mock_probe_runner(model: CatalogModel, role: str, prompt: str) -> ProbeSample:
    """Deterministic offline simulator returning realistic latency and tokens."""
    seed = hashlib.sha256(f"{model.id}:{role}".encode()).digest()
    mult = 3.0 if ("opus" in model.id or "pro" in model.id) else 1.0
    await asyncio.sleep(0)
    t_in = max(64, len(prompt.split()) * 8 + (seed[1] % 120))
    lat = round(120.0 + (seed[0] % 180) * mult, 2)
    return ProbeSample(True, lat, t_in, 90 + (seed[2] % 240))


def _tok(u: Mapping[str, Any], *keys: str) -> int:
    return next((int(u[k]) for k in keys if u.get(k) is not None), 0)


async def _live_probe_runner(
    model: CatalogModel, role: str, prompt: str
) -> ProbeSample:
    from scripts.record_cassette import DEFAULT_API_KEY_ENV, call_live_provider

    env_var = DEFAULT_API_KEY_ENV.get(model.provider, "OPENAI_API_KEY")
    api_key = os.environ.get(env_var, "").strip()
    if not api_key:
        return ProbeSample(False, 0.0, 0, 0, f"Missing {env_var}")
    t0 = time.perf_counter()
    try:
        fn = call_live_provider
        _, resp, _ = await asyncio.to_thread(
            fn, model.provider, model.id, f"[{role}] {prompt}", api_key, max_tokens=256
        )
    except Exception as exc:
        return ProbeSample(
            False, round((time.perf_counter() - t0) * 1000.0, 2), 0, 0, str(exc)
        )
    u = resp.get("usage") or resp.get("usageMetadata") or {}
    t_in = _tok(u, "input_tokens", "prompt_tokens", "promptTokenCount")
    t_out = _tok(u, "output_tokens", "completion_tokens", "candidatesTokenCount")
    return ProbeSample(True, round((time.perf_counter() - t0) * 1000.0, 2), t_in, t_out)


def _aggregate(
    role: str, model: CatalogModel, samples: Sequence[ProbeSample]
) -> ModelRoleResult:
    ok = [s for s in samples if s.ok]
    lats = [s.latency_ms for s in ok]
    tot = Decimal("0")
    for s in ok:
        tot += compute_cost_usd(model, tokens_in=s.tokens_in, tokens_out=s.tokens_out)
    tot = tot.quantize(_USD_Q, ROUND_HALF_UP)
    avg = (tot / len(ok)).quantize(_USD_Q, ROUND_HALF_UP) if ok else Decimal("0.000000")
    mean_v = round(statistics.fmean(lats), 2) if lats else 0.0
    in_avg = round(statistics.fmean([s.tokens_in for s in ok]), 1) if ok else 0.0
    out_avg = round(statistics.fmean([s.tokens_out for s in ok]), 1) if ok else 0.0
    p50, p95 = percentile_ms(lats, 50.0), percentile_ms(lats, 95.0)
    head = (
        role,
        model.id,
        model.provider,
        len(samples),
        len(ok),
        len(samples) - len(ok),
    )
    return ModelRoleResult(*head, mean_v, p50, p95, in_avg, out_avg, avg, tot)


async def benchmark_suite(
    models: Sequence[CatalogModel],
    roles: Sequence[str],
    *,
    runs: int = 1,
    runner: ProbeRunner | None = None,
    mock: bool = True,
) -> list[ModelRoleResult]:
    """Run probes for every eligible (role, model) pair and aggregate metrics."""
    active = runner or (mock_probe_runner if mock else _live_probe_runner)
    results: list[ModelRoleResult] = []
    for role in roles:
        prompt = DEFAULT_ROLE_PROMPTS.get(role, f"Benchmark probe for role {role}.")
        for m in models:
            if not m.role_tags or role in m.role_tags:
                samples = [await active(m, role, prompt) for _ in range(max(1, runs))]
                results.append(_aggregate(role, m, samples))
    return sorted(results, key=lambda r: (r.role, r.avg_cost_usd, r.p50_ms))


def format_results_table(results: Sequence[ModelRoleResult]) -> str:
    """Format benchmark results into a fixed-width CLI comparison table."""
    hdr = f"{'ROLE':<12} {'MODEL':<20} {'PROVIDER':<14} {'OK/RUNS':<8} "
    hdr += f"{'P50(ms)':>9} {'P95(ms)':>9} {'AVG_USD':>12}"
    rows = [hdr, "-" * len(hdr)]
    for r in results:
        ok_s = f"{r.ok_runs}/{r.runs}"
        left = f"{r.role:<12} {r.model_id:<20} {r.provider:<14} {ok_s:<8}"
        rows.append(f"{left} {r.p50_ms:>9.2f} {r.p95_ms:>9.2f} {r.avg_cost_usd!s:>12}")
    return "\n".join(rows)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for model/role latency and cost benchmarking."""
    p = argparse.ArgumentParser(description="Benchmark model latency and USD cost.")
    p.add_argument("--catalog", type=Path, default=None)
    p.add_argument("--role", action="append", default=[])
    p.add_argument("--model", action="append", default=[])
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--live", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--out", type=Path, default=None)
    a = p.parse_args(list(argv) if argv is not None else None)
    models = load_catalog_models(a.catalog)
    if a.model:
        models = [m for m in models if m.id in set(a.model)]
    roles = list(a.role or DEFAULT_ROLE_PROMPTS)
    res = asyncio.run(benchmark_suite(models, roles, runs=a.runs, mock=not a.live))
    payload = [r.to_dict() for r in res]
    if a.out is not None:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(payload, indent=2) + "\n", "utf-8")
    print(json.dumps(payload, indent=2) if a.json else format_results_table(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
