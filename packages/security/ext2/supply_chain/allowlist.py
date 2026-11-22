"""Hash-and-publisher allowlist for skills, MCP servers, and connectors."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class AllowedArtifact(BaseModel):
    """Approved skill, MCP, or connector pinned to publisher and SHA-256 hash."""

    model_config = ConfigDict(frozen=True)

    name: str
    publisher: str
    sha256: str


class SupplyChainAllowlist:
    """In-memory allowlist requiring re-approval whenever an artifact's hash changes."""

    def __init__(self) -> None:
        self._approved: dict[str, AllowedArtifact] = {}

    def register(self, artifact: AllowedArtifact) -> None:
        """Register or re-approve an artifact pinned to publisher + sha256."""
        self._approved[artifact.name.strip().lower()] = artifact

    def verify(self, name: str, publisher: str, sha256: str) -> tuple[bool, str]:
        """Verify artifact identity and hash; reject unapproved or mutated hashes."""
        entry = self._approved.get(name.strip().lower())
        if entry is None:
            return False, "not_in_allowlist"
        if entry.publisher.strip().lower() != publisher.strip().lower():
            return False, "publisher_mismatch"
        if entry.sha256 != sha256:
            return False, "hash_changed_reapproval_required"
        return True, "approved"
