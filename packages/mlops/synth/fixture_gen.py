"""Synthetic file and mock web page fixture generator with zero real user data."""

from __future__ import annotations

import re
from dataclasses import dataclass

_REAL_EMAIL_RE = re.compile(
    r"[a-zA-Z0-9_.+-]+@(?!example\.invalid\b)[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"
)
_THAI_ID_RE = re.compile(r"\b\d{13}\b")
_PHONE_RE = re.compile(r"\b0[689]\d{8}\b")


@dataclass(frozen=True, slots=True)
class SyntheticFixture:
    fixture_id: str
    kind: str
    filename: str
    content: str
    is_synthetic: bool = True


def contains_real_user_data(text: str) -> bool:
    """Return True if text appears to contain emails, citizen IDs, or phones."""
    return bool(
        _REAL_EMAIL_RE.search(text)
        or _THAI_ID_RE.search(text)
        or _PHONE_RE.search(text)
    )


class FixtureGenerator:
    """Generates synthetic documents and mock HTML fixtures free of real user PII."""

    def generate_mock_webpage(
        self, fixture_id: str, title: str, fields: tuple[str, ...]
    ) -> SyntheticFixture:
        inputs = "\n".join(
            f'  <input name="{f}" placeholder="synthetic_{f}" />' for f in fields
        )
        html = (
            f"<html><head><title>{title}</title></head>\n"
            f"<body><form data-synthetic='true'>\n{inputs}\n</form></body></html>"
        )
        if contains_real_user_data(html):
            raise ValueError("Generated fixture violated zero-real-user-data policy")
        return SyntheticFixture(
            fixture_id=fixture_id,
            kind="web_page",
            filename=f"{fixture_id}.html",
            content=html,
            is_synthetic=True,
        )

    def generate_csv_fixture(self, fixture_id: str, rows: int = 3) -> SyntheticFixture:
        lines = ["record_id,contact_email,region"]
        for i in range(rows):
            lines.append(f"SYN-{i:04d},synthetic_{i}@example.invalid,TH-SIM")
        content = "\n".join(lines)
        if contains_real_user_data(content):
            raise ValueError("Generated fixture violated zero-real-user-data policy")
        return SyntheticFixture(
            fixture_id=fixture_id,
            kind="csv",
            filename=f"{fixture_id}.csv",
            content=content,
            is_synthetic=True,
        )
