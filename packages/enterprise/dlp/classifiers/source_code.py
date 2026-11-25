"""Proprietary source code and license header classifier."""

from __future__ import annotations

import re

from packages.enterprise.dlp.classifiers import ClassifierMatch, make_match

_DEFAULT_LICENSE_MARKERS: tuple[str, ...] = (
    "CONFIDENTIAL - PROPRIETARY",
    "STRICTLY CONFIDENTIAL",
    "DO NOT DISTRIBUTE",
    "PROPRIETARY AND CONFIDENTIAL",
)


class SourceCodeClassifier:
    """Detects org-specific repository references and proprietary code headers."""

    def __init__(
        self,
        org_repos: tuple[str, ...] = (),
        proprietary_markers: tuple[str, ...] = _DEFAULT_LICENSE_MARKERS,
        package_prefixes: tuple[str, ...] = (),
    ) -> None:
        self._org_repos = org_repos
        self._markers = proprietary_markers
        self._prefixes = package_prefixes

    def classify(self, text: str) -> list[ClassifierMatch]:
        """Scan text for proprietary headers, internal repos, or package prefixes."""
        matches: list[ClassifierMatch] = []
        for marker in self._markers:
            for m in re.finditer(re.escape(marker), text, re.IGNORECASE):
                matches.append(
                    make_match(
                        "source_code_proprietary",
                        text,
                        m.start(),
                        m.end(),
                        severity="high",
                    )
                )
        for repo in self._org_repos:
            for m in re.finditer(re.escape(repo), text):
                matches.append(
                    make_match(
                        "source_code_internal_repo",
                        text,
                        m.start(),
                        m.end(),
                        severity="high",
                    )
                )
        for prefix in self._prefixes:
            pattern = re.compile(rf"\b{re.escape(prefix)}[.\w/]+")
            for m in pattern.finditer(text):
                matches.append(
                    make_match(
                        "source_code_internal_pkg",
                        text,
                        m.start(),
                        m.end(),
                        severity="medium",
                    )
                )
        return matches


__all__ = ["SourceCodeClassifier"]
