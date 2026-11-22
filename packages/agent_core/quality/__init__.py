"""Quality assurance package: rubrics, citations, cross-check, hallucination guard."""

from __future__ import annotations

from packages.agent_core.quality.citation_check import (
    CitationCheckResult,
    check_citations,
)
from packages.agent_core.quality.fact_cross_check import (
    FactClaim,
    FactCrossCheckResult,
    cross_check_facts,
)
from packages.agent_core.quality.hallucination_guard import (
    HallucinationReport,
    detect_ungrounded_entities,
)
from packages.agent_core.quality.language_quality import (
    LanguageQualityResult,
    check_language_quality,
)
from packages.agent_core.quality.rubrics import RUBRICS, QualityRubric, get_rubric
from packages.agent_core.quality.self_check import (
    JudgeVerdict,
    SelfChecker,
    SelfCheckOutcome,
)

__all__ = [
    "RUBRICS",
    "CitationCheckResult",
    "FactClaim",
    "FactCrossCheckResult",
    "HallucinationReport",
    "JudgeVerdict",
    "LanguageQualityResult",
    "QualityRubric",
    "SelfCheckOutcome",
    "SelfChecker",
    "check_citations",
    "check_language_quality",
    "cross_check_facts",
    "detect_ungrounded_entities",
    "get_rubric",
]
