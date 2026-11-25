"""Runnable example: interactive approval bridge via Ext1 Slack connector.

Release scope note: Ext2 native channels enabled in this release are
`web_widget`, `line_oa`, `telegram`, and `discord` (paired with `line_ext`).
Slack approval notifications and button callbacks bridge via the existing
Ext1 Slack connector.
"""

from __future__ import annotations

import json
from typing import Any


def build_slack_approval_blocks(
    approval_id: str,
    connector_id: str,
    action_summary: str,
) -> dict[str, Any]:
    """Build a Slack Block Kit interactive approval card for Ext1 Slack bridge."""
    return {
        "blocks": [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Approval Required* (`{connector_id}`)\n{action_summary}",
                },
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Approve"},
                        "style": "primary",
                        "action_id": "iris_approve",
                        "value": approval_id,
                    },
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Reject"},
                        "style": "danger",
                        "action_id": "iris_reject",
                        "value": approval_id,
                    },
                ],
            },
        ]
    }


def main() -> None:
    """Print a sample Slack approval card payload."""
    card = build_slack_approval_blocks(
        approval_id="apr_01JDEMO",
        connector_id="stripe",
        action_summary="Send payment reminder for invoice INV-2026-042",
    )
    print(json.dumps(card, indent=2))


if __name__ == "__main__":
    main()
