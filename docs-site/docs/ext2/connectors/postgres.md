# PostgreSQL Connector (Read-Only, Ext2)

Connect PostgreSQL databases strictly in **read-only (`mode: ro`)** for reporting and data quality audits.

- **Default Mode:** `ro` (strictly read-only)
- **Auth:** Connection URI with a dedicated read-only DB role (`SELECT` only)
- **Safety:** Enforces `default_transaction_read_only = on` and statement timeout (`statement_timeout = 15000ms`).
