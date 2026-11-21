"""Idempotent seed script for 12 built-in task templates.

Callers: Database bootstrap CLI commands and unit tests.
Constraints: Upserts by unique slug without overwriting user-owned templates.
"""

from __future__ import annotations

import asyncio
from typing import Any, Final

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models.task_template import TaskTemplateModel
from packages.db.unit_of_work import UnitOfWork

DEFAULT_TEMPLATES: Final[tuple[dict[str, Any], ...]] = (
    {
        "slug": "research_report",
        "title": "Deep Research Report",
        "description": "Synthesize multi-source web research into a cited report.",
        "prompt": (
            "Research {{topic}} focusing on {{angle}} and produce a cited report."
        ),
        "variables": [
            {"key": "topic", "label": "Topic", "type": "string", "required": True},
            {
                "key": "angle",
                "label": "Focus Angle",
                "type": "string",
                "required": False,
            },
        ],
        "category": "research",
    },
    {
        "slug": "competitor_analysis",
        "title": "Competitor Analysis",
        "description": "Compare pricing, features, and positioning across competitors.",
        "prompt": "Analyze competitors for {{product}} in {{market}}.",
        "variables": [
            {"key": "product", "label": "Product", "type": "string", "required": True},
            {"key": "market", "label": "Market", "type": "string", "required": True},
        ],
        "category": "strategy",
    },
    {
        "slug": "data_dashboard",
        "title": "Data Profiling & Charts",
        "description": "Profile a dataset and generate summary charts.",
        "prompt": "Profile {{dataset_path}} and visualize key trends for {{metric}}.",
        "variables": [
            {
                "key": "dataset_path",
                "label": "Dataset",
                "type": "string",
                "required": True,
            },
            {"key": "metric", "label": "Metric", "type": "string", "required": False},
        ],
        "category": "data",
    },
    {
        "slug": "code_review",
        "title": "Pull Request Code Review",
        "description": "Audit code changes for correctness, security, and tests.",
        "prompt": "Review {{repo}} PR {{pr_number}} for bugs and security risks.",
        "variables": [
            {"key": "repo", "label": "Repository", "type": "string", "required": True},
            {
                "key": "pr_number",
                "label": "PR Number",
                "type": "string",
                "required": True,
            },
        ],
        "category": "engineering",
    },
    {
        "slug": "slide_deck",
        "title": "Executive Slide Deck",
        "description": "Create a structured presentation deck from an outline.",
        "prompt": "Create a {{slide_count}}-slide deck about {{subject}}.",
        "variables": [
            {"key": "subject", "label": "Subject", "type": "string", "required": True},
            {
                "key": "slide_count",
                "label": "Slides",
                "type": "number",
                "required": False,
            },
        ],
        "category": "productivity",
    },
    {
        "slug": "email_campaign",
        "title": "Outreach Email Sequence",
        "description": "Draft a personalized multi-step email outreach sequence.",
        "prompt": "Draft a 3-step email campaign for {{audience}} about {{offer}}.",
        "variables": [
            {
                "key": "audience",
                "label": "Audience",
                "type": "string",
                "required": True,
            },
            {"key": "offer", "label": "Offer", "type": "string", "required": True},
        ],
        "category": "marketing",
    },
    {
        "slug": "sop_writer",
        "title": "Standard Operating Procedure",
        "description": "Document a repeatable team workflow as an SOP.",
        "prompt": "Write an SOP for {{process_name}} owned by {{team}}.",
        "variables": [
            {
                "key": "process_name",
                "label": "Process",
                "type": "string",
                "required": True,
            },
            {"key": "team", "label": "Team", "type": "string", "required": False},
        ],
        "category": "operations",
    },
    {
        "slug": "seo_audit",
        "title": "Technical SEO Audit",
        "description": "Inspect metadata, headings, and crawlability of a site.",
        "prompt": "Perform a technical SEO audit for {{url}}.",
        "variables": [
            {"key": "url", "label": "Website URL", "type": "string", "required": True},
        ],
        "category": "marketing",
    },
    {
        "slug": "literature_review",
        "title": "Academic Literature Review",
        "description": "Summarize recent papers and open questions on a topic.",
        "prompt": "Summarize recent papers on {{field}} since {{year}}.",
        "variables": [
            {
                "key": "field",
                "label": "Research Field",
                "type": "string",
                "required": True,
            },
            {"key": "year", "label": "Start Year", "type": "number", "required": False},
        ],
        "category": "research",
    },
    {
        "slug": "financial_summary",
        "title": "Financial Statement Summary",
        "description": "Extract KPIs and variance highlights from financial filings.",
        "prompt": "Summarize financial performance for {{company}} in {{period}}.",
        "variables": [
            {"key": "company", "label": "Company", "type": "string", "required": True},
            {"key": "period", "label": "Period", "type": "string", "required": True},
        ],
        "category": "finance",
    },
    {
        "slug": "bug_triage",
        "title": "Issue & Bug Triage",
        "description": "Reproduce, classify, and propose fixes for bug reports.",
        "prompt": "Triage bug report {{issue_ref}} in {{component}}.",
        "variables": [
            {
                "key": "issue_ref",
                "label": "Issue Ref",
                "type": "string",
                "required": True,
            },
            {
                "key": "component",
                "label": "Component",
                "type": "string",
                "required": False,
            },
        ],
        "category": "engineering",
    },
    {
        "slug": "meeting_notes",
        "title": "Meeting Notes & Action Items",
        "description": "Convert raw transcript into decisions and action items.",
        "prompt": "Extract decisions and action items from {{transcript}}.",
        "variables": [
            {
                "key": "transcript",
                "label": "Transcript",
                "type": "string",
                "required": True,
            },
        ],
        "category": "productivity",
    },
)


def _apply_fields(target: TaskTemplateModel, spec: dict[str, Any]) -> None:
    target.owner_type = "system"
    target.owner_id = None
    target.title = str(spec["title"])
    target.description = str(spec["description"])
    target.prompt = str(spec["prompt"])
    target.variables = list(spec["variables"])
    target.category = str(spec["category"])
    target.visibility = "public"


async def seed_templates(uow: UnitOfWork) -> list[TaskTemplateModel]:
    """Upsert the 12 built-in task templates idempotently."""
    seeded: list[TaskTemplateModel] = []
    for spec in DEFAULT_TEMPLATES:
        slug = str(spec["slug"])
        stmt = select(TaskTemplateModel).where(TaskTemplateModel.slug == slug)
        existing = await uow.session.scalar(stmt)
        if existing is not None:
            if existing.owner_type == "system":
                _apply_fields(existing, spec)
            seeded.append(existing)
            continue

        tpl = TaskTemplateModel(slug=slug)
        _apply_fields(tpl, spec)
        try:
            async with uow.session.begin_nested():
                uow.session.add(tpl)
                await uow.flush()
            seeded.append(tpl)
        except IntegrityError:
            raced = await uow.session.scalar(stmt)
            if raced is not None:
                seeded.append(raced)
    await uow.flush()
    return seeded


async def main(database_url: str | None = None) -> int:
    """Connect to the configured database, seed built-in templates, and close."""
    engine = create_db_engine(database_url)
    factory = create_session_factory(engine)
    try:
        async with UnitOfWork(factory) as uow:
            templates = await seed_templates(uow)
            return len(templates)
    finally:
        await close_engine(engine)


if __name__ == "__main__":
    asyncio.run(main())

__all__ = ["DEFAULT_TEMPLATES", "main", "seed_templates"]
