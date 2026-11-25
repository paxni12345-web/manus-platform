# Stripe Connector (Ext2)

Connect Stripe to inspect invoices, charges, subscriptions, and payout summaries.

> **Security & Approval Policy:** The Stripe Ext2 connector runs in **read-only (`mode: ro`) by default**. All connector write, send, refund, or payment operations require explicit **human approval** before execution.

- **Default Mode:** `ro` (read-only)
- **Auth:** Restricted API Key (read-only scopes by default)
- **Approval Gate:** Mandatory human approval for any write, send, invoice finalization, refund, or payment operation.

## Common Tools

- `stripe.list_invoices` — Read invoice statuses and overdue balances
- `stripe.list_charges` — Inspect payment charges and settlement status
- `stripe.get_subscription` — Read subscription plan and billing cycle
