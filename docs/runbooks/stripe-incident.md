# Runbook: Stripe Billing & Credit Ledger Incidents

**Scope**: Webhook backlog/stalls, credit balance vs ledger mismatches, orphaned credit holds, or mass payment failures (`E9`).

---

## 1. Symptoms & Dashboards

- **Grafana**: `Manus Platform — Billing, Credits & Stripe` (`infra/grafana/dashboards/billing.json`).
- **Key alerts**:
  - `stripe_webhook_events_total{status="failed"}` spike or queue backlog.
  - `billing_credit_holds_active` growing without matching `billing_credit_settled_total`.
  - `billing_payment_failures_total` spike (`invoice.payment_failed` webhooks).

---

## 2. Incident Scenarios & Triage

### A. Stuck or Replayed Stripe Webhooks
1. **Check webhook ingestion logs**:
   Verify `STRIPE_WEBHOOK_SECRET` matches the active Stripe endpoint secret; signature mismatches return `400`/`401` and cause Stripe retries.
2. **Inspect `stripe_events` table**:
   Check `stripe_events` for `event_id` deduplication state and `processed_at IS NULL` rows.
3. **Replay safely**:
   `StripeWebhookHandler` is idempotent on `event_id` and tolerates out-of-order delivery (`invoice.paid` before `invoice.created`). Re-delivering missed events from the Stripe Dashboard is safe.

### B. Credit Balance vs Ledger Mismatch
1. **Verify append-only `credit_ledger` invariants**:
   Compute `net_ledger_delta(entries)` (`grant + refund + release - consume - hold - expire`) for the affected `owner` and compare against `credit_balances` view.
2. **Check orphaned holds**:
   If a worker crashed mid-task, `hold` entries may remain open without `consume` or `release`.
3. **Run/verify `apps/worker/billing_settler.py`**:
   Confirm the settler sweep is running and releasing holds older than the configured TTL (`max_hold_age_seconds`).

### C. Mass Payment Failures (`invoice.payment_failed`)
1. **Check Stripe Status & Incident Feed**:
   Confirm whether failures are isolated to a card network/issuing bank or a Stripe API outage.
2. **Verify Grace Period & Downgrade Behavior**:
   Ensure subscriptions in `past_due` or `cancel_at_period_end` retain entitlements only until `current_period_end`, and do not double-charge on retry.
3. **Notify Affected Owners**:
   Direct users to `/billing` -> `Manage Billing` (Stripe Customer Portal) to update payment methods.

---

## 3. Verification After Mitigation

1. Confirm `billing_credit_holds_active` returns to baseline and `billing_orphan_holds_released_total` stops climbing.
2. Reconcile `SELECT owner, SUM(...) FROM credit_ledger GROUP BY owner` against `credit_balances`.
3. Confirm new Stripe test checkout + webhook (`invoice.paid`) completes end-to-end.
