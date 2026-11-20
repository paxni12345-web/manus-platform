# Deterministic Sample Files (`tests/fixtures/sample_files`)

This directory documents the deterministic binary and structured sample fixtures used by document-reading tools (`file_read`), Python execution/analysis tests, upload scanning tests, and agent evaluations (`T02_csv_chart`, `T24_upload_analyze`).

## Important Manifest Rule

Only this `README.md` is tracked in `docs/plan/manifest.json` (`tests/fixtures/sample_files/README.md`).  
Do **not** commit generated `.csv`, `.pdf`, `.docx`, or `.json` files directly unless added to the manifest — `scripts/check_manifest.py` verifies that all files on disk match `manifest.json`. Instead, generate or verify them on demand (into a test temporary directory or when preparing local fixtures) using [`scripts/make_fixtures.py`](../../../scripts/make_fixtures.py).

## Generated Fixtures (`scripts/make_fixtures.py`)

Running `scripts/make_fixtures.py` produces four byte-for-byte reproducible files using pure Python stdlib and a fixed ZIP timestamp `(2026, 1, 1, 0, 0, 0)`:

1. **`sample.csv`**
   - **Encoding**: UTF-8 with `\n` line endings.
   - **Columns**: `date,region,product,units,unit_price_usd,total_usd`.
   - **Rows**: 5 Q1 2026 regional sales records (`Bangkok`, `Chiang Mai`, `Phuket`, `Khon Kaen`) summing to `$3,769.00` USD across 27 units.
2. **`sample.pdf`**
   - **Format**: Valid PDF 1.4 single-page document (`Helvetica`, MediaBox `612x792`) with deterministic xref offsets.
   - **Contents**: `"Manus Platform Deterministic Sample PDF"` and `"Fixture version 1.0.0 - Q1 sales summary: $3,769.00 USD"`.
3. **`sample.docx`**
   - **Format**: Minimal valid OOXML `.docx` ZIP archive (`[Content_Types].xml`, `_rels/.rels`, `word/document.xml`) with fixed entry permissions and timestamps.
   - **Contents**: Two paragraphs identifying the deterministic sample document.
4. **`sample_payloads.json`**
   - **Format**: Formatted JSON (`indent=2`) aligned with `packages/contracts` (`CONTRACT_VERSION = "1.0.0"`).
   - **Contents**: Canonical `create_task_request` (with default Cost Guard `$1.00 / 80 steps / 1800s`), `task_started_event`, and `tool_call_event`.

## Commands

Generate into a temporary directory during tests or local prep:

```bash
.venv/bin/python scripts/make_fixtures.py --output-dir /tmp/manus-sample-fixtures --json
```

Verify existing fixtures against deterministic SHA-256 checksums without modifying files:

```bash
.venv/bin/python scripts/make_fixtures.py --output-dir /tmp/manus-sample-fixtures --check --json
```

Generate only a subset with `--only`:

```bash
.venv/bin/python scripts/make_fixtures.py --output-dir /tmp/manus-sample-fixtures --only sample.csv --only sample.pdf
```
