# Thailand Tax & e-Tax Invoice Setup (`tax-setup-th`)

Configure Thai VAT (7%), Withholding Tax (WHT / ภ.ง.ด. 3, 53), and e-Tax Invoice metadata for billing and accounting workflows.

> **Legal & Tax Disclaimer:** The information, templates, and calculations provided in this documentation and related agent workflows are for **general informational and operational preparation purposes only** and do **not** constitute legal, accounting, or tax advice. Thai Revenue Department (กรมสรรพากร) regulations and rates are subject to change. Always consult a licensed Thai Certified Public Accountant (CPA) or qualified tax advisor before filing returns or issuing official tax invoices.

## Configuration Fields

1. **Legal Entity Name (TH / EN)** and **13-digit Tax ID (เลขประจำตัวผู้เสียภาษี)**
2. **Branch Code** (`00000` for Head Office / สำนักงานใหญ่)
3. **VAT Registration Status** (7% standard rate)
4. **Default WHT Categories** (e.g., 3% services, 5% rental, 1% transport)

## Integration

Pair with `flowaccount` or `peak` connectors in `mode: ro` to draft summaries; submitting filings or issuing official invoices always requires human approval.
