"""Unit tests for TaskTemplate, TemplateVariable, and TemplateInstantiateRequest.

Target: packages/contracts/template.py.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.task import TaskMode
from packages.contracts.template import (
    TaskTemplate,
    TemplateInstantiateRequest,
    TemplateVariable,
)


def test_template_validates_all_prompt_placeholders_are_declared() -> None:
    """Declared variables match {{var}} placeholders; undeclared vars fail."""
    tmpl = TaskTemplate(
        id="market-research",
        title="Market Research",
        prompt="Research {{topic}} in {{region}}.",
        variables=[
            TemplateVariable(key="topic", label="Topic"),
            TemplateVariable(key="region", label="Region", default="TH"),
        ],
        mode=TaskMode.deep,
    )
    assert tmpl.mode == TaskMode.deep

    req = TemplateInstantiateRequest(
        template_id=tmpl.id,
        values={"topic": "EV", "region": "SEA"},
    )
    assert req.values["topic"] == "EV"

    with pytest.raises(ValidationError, match="undeclared"):
        TaskTemplate(
            id="bad-tmpl",
            title="Bad",
            prompt="Analyze {{topic}} and {{missing_var}}",
            variables=[TemplateVariable(key="topic", label="Topic")],
        )

    with pytest.raises(ValidationError, match="Duplicate"):
        TaskTemplate(
            id="dup-tmpl",
            title="Dup",
            prompt="Analyze {{topic}}",
            variables=[
                TemplateVariable(key="topic", label="A"),
                TemplateVariable(key="topic", label="B"),
            ],
        )
