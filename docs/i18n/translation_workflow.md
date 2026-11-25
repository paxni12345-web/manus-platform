# Translation Workflow & Quality Gates

This document defines the end-to-end localization workflow for **Iris / Manus Platform** (`th` default, `en` switchable, plus extension catalogs).

## 1. Workflow Stages

1. **Source Authoring (`en` / `th`)**
   - Add keys to `apps/web/src/i18n/messages/en.json` (and `ext/en.json` for extension surfaces).
   - Keep `{placeholder}` tokens ASCII snake/camelCase (e.g., `{count}`, `{version}`).
2. **Machine-Assisted Draft**
   - Generate initial translations for target locales.
   - Mark the locale `reviewed: false` in the locale review manifest until verified.
3. **Native-Speaker Review**
   - A native reviewer verifies tone, domain terminology (e.g. Buddhist Era พ.ศ. dates, THB `฿` formatting, legal/tax disclaimers), and placeholder integrity.
   - Flip `reviewed: true` with `reviewer` and `reviewedAt` metadata.
4. **Public Release Gate**
   - `getPublicLocales()` in `apps/web/src/i18n/reviewed_flags.ts` hides any locale where `reviewed !== true` from public language selectors.
   - Unreviewed locales remain accessible only via explicit feature flags or internal QA.

## 2. Automated Quality Gates

Every PR touching translation catalogs or i18n helpers must pass:

- **Key & Placeholder Parity (TS)**: `pnpm --filter web exec vitest run src/i18n`
- **Type Safety**: `pnpm --filter web typecheck`
- **Coverage & Placeholder Audit (Python)**:
  ```bash
  python scripts/i18n_coverage.py --catalogs-dir apps/web/src/i18n/messages --ref en
  ```
- **Missing-Key Safety**: `translateWithFallback` never renders raw dot-path keys (`a.b.c`) in the UI; missing keys fall back along `buildFallbackChain()` and emit telemetry via `onMissing`.
