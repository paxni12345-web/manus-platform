"""Built-in safe policy templates for shop, finance, support, and education."""

from __future__ import annotations

from typing import Final

POLICY_TEMPLATES: Final[dict[str, str]] = {
    "shop": "\n".join(
        [
            "default ask",
            (
                "rule shop_block_tainted_pay: deny tool create_payment "
                'when tainted() reason "Block tainted payment"'
            ),
            (
                "rule shop_high_refund: ask tool refund_* "
                'when amount_over(5000) reason "Large refund needs review"'
            ),
            (
                "rule shop_read_catalog: allow tool catalog_* "
                'when role_is("agent") reason "Allow catalog reads"'
            ),
        ]
    ),
    "finance": "\n".join(
        [
            "default deny",
            (
                "rule fin_block_taint: deny tool transfer_* "
                'when tainted() reason "Block tainted transfers"'
            ),
            (
                "rule fin_after_hours: ask tool create_payment "
                'when time_between(20, 6) reason "After-hours payment"'
            ),
            (
                "rule fin_analyst_read: allow tool report_* "
                'when role_is("analyst") reason "Allow analyst reports"'
            ),
        ]
    ),
    "support": "\n".join(
        [
            "default ask",
            (
                "rule sup_tainted_email: ask tool send_email "
                'when tainted("untrusted_web") reason "Confirm web-derived email"'
            ),
            (
                "rule sup_kb_search: allow tool kb_* "
                'when not tainted() reason "Allow clean KB lookup"'
            ),
            (
                "rule sup_no_delete: deny tool bulk_delete "
                'when role_is("support") reason "Support cannot bulk delete"'
            ),
        ]
    ),
    "education": "\n".join(
        [
            "default ask",
            (
                "rule edu_allowed_domains: allow tool web_fetch "
                'when domain_in("edu", "wikipedia.org") '
                'reason "Trusted academic domain"'
            ),
            (
                "rule edu_block_secret: deny tool * "
                'when tainted("secret") reason "Never leak secrets"'
            ),
            (
                "rule edu_student_read: allow tool file_read "
                'when role_is("student") reason "Allow reading course files"'
            ),
        ]
    ),
}


def get_template(name: str) -> str:
    """Return a built-in policy template by name (shop, finance, support, education)."""
    key = name.strip().lower()
    if key not in POLICY_TEMPLATES:
        raise KeyError(f"Unknown policy template '{name}'.")
    return POLICY_TEMPLATES[key]
