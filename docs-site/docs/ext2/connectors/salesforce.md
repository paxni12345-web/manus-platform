# Salesforce Connector (Ext2)

Connect Salesforce CRM to read accounts, opportunities, and pipeline stages.

- **Default Mode:** `ro` (read-only)
- **Auth:** OAuth 2.0 (`api`, `refresh_token`)
- **Approval Gate:** Any record creation or stage update requires human approval.

## Common Tools

- `salesforce.query_soql` — Run read-only SOQL queries
- `salesforce.get_opportunity` — Fetch opportunity details
