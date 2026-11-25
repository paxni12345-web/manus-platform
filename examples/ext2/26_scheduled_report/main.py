"""Runnable example: define a weekly scheduled report payload."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True, slots=True)
class ScheduleDefinition:
    """Scheduled task payload for Iris Schedules API."""

    name: str
    cron: str
    timezone: str
    template_id: str
    variables: dict[str, str]


def main() -> None:
    """Print a valid Monday 09:00 Asia/Bangkok weekly review schedule."""
    schedule = ScheduleDefinition(
        name="Weekly Business Review (TH)",
        cron="0 9 * * 1",
        timezone="Asia/Bangkok",
        template_id="weekly-business-review",
        variables={"period": "last 7 days", "focus_metrics": "revenue, pipeline"},
    )
    print(json.dumps(asdict(schedule), indent=2))


if __name__ == "__main__":
    main()
