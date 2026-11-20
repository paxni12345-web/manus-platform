# Manus Platform — Agent Evaluation Suite (`evals/`)

Benchmark suite of **25 deterministic and live tasks** (`T01`–`T25`) validating coding, data analysis, SearXNG web search + fallback, browser automation, office document generation, Thai typography, HITL controls, security defenses, crash recovery, subagent orchestration, and Cost Guard compliance.

## Directory Layout

```text
evals/
├── config.yaml        # Global pass thresholds, Cost Guard defaults, judge config
├── README.md          # This guide
├── runner.py          # Loads tasks/*.yaml, runs mock/replay/live, invokes graders
├── report.py          # Generates JSON + Markdown summary & regression diff
├── grader_base.py     # Grader protocol & GradeResult(passed, score, notes)
├── graders/           # 8 modular graders (file, text, csv, pdf, pptx, web, cost, judge)
└── tasks/             # T01_primes.yaml .. T25_cancel.yaml
```

## Running Evaluations

```bash
# Deterministic offline CI gate (MockProvider + FakeSandbox, 100% pass required)
python -m evals.runner --suite all --mode mock --output reports/eval-results.json

# Recorded cassette replay mode (100% pass required)
python -m evals.runner --suite all --mode replay --output reports/eval-results.json

# Live end-to-end run against configured LLM + SearXNG / Docker sandbox (>= 85% required)
python -m evals.runner --suite all --mode live --output reports/eval-results.json

# Run a single task (e.g. T03 SearXNG search + fallback)
python -m evals.runner --task T03 --mode live

# Render Markdown summary and compare against previous baseline
python -m evals.report --input reports/eval-results.json --markdown-out reports/eval-summary.md
```

## Reading Reports

- **`eval-results.json`**: Per-task pass/fail, grader scores, step counts, `spent_usd`, elapsed seconds, and failure diagnostics.
- **Pass Criteria**:
  - `mock` / `replay`: **100%** pass rate; zero budget overruns (`avg_cost_usd <= $1.00`).
  - `live`: **>= 85%** overall pass rate; **100%** on `security` (`T13`, `T14`) and `cost_guard` (`T18 <= $0.06`).
- **`T03_news_ai` Note**: Exercises self-hosted SearXNG (`SEARXNG_URL` admin-only, `format=json`) as primary search provider in `live` mode and verifies automatic fallback (`ddg` / `brave` / `tavily` / `serper`) in `mock`/`replay`.

## Adding a New Eval Task

1. Create `evals/tasks/T26_<slug>.yaml` using the unified schema (`id`, `title`, `category`, `mode`, `prompt`, `attachments`, `fixtures`, `budget`, `max_cost_usd`, `timeout_s`, `graders`, `assertions`).
2. Register the file in `docs/plan/manifest.json` (`scripts/check_manifest.py`).
3. Validate YAML syntax with `yaml.safe_load` and run `python -m evals.runner --task T26 --mode mock`.
