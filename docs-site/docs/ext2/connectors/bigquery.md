# BigQuery Connector (Ext2)

Connect Google BigQuery to run read-only analytical SQL queries with byte-scan limits.

- **Default Mode:** `ro` (read-only, `bigquery.jobs.create` + `bigquery.tables.getData`)
- **Auth:** GCP Service Account JSON (least-privilege)
- **Safety:** Enforces `maximum_bytes_billed` dry-run guardrails before executing queries.
