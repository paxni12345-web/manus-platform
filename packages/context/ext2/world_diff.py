"""World diff: detects file, URL, and variable changes between checkpoint and resume."""

from __future__ import annotations

from pydantic import BaseModel, Field

from packages.context.ext2.world_state import WorldStateSnapshot


class WorldChange(BaseModel):
    """Single detected external state change."""

    kind: str = Field(min_length=1)  # file | url | variable
    key: str = Field(min_length=1)
    change_type: str = Field(min_length=1)  # added | modified | deleted
    detail: str = ""


class WorldDiffReport(BaseModel):
    """Structured summary of all external world changes since checkpoint."""

    checkpoint_id: str
    resume_id: str
    changes: list[WorldChange] = Field(default_factory=list)

    @property
    def has_changes(self) -> bool:
        """Return True if any external dependency changed."""
        return bool(self.changes)

    def summarize(self) -> str:
        """Render a concise human/agent-readable diff summary."""
        if not self.changes:
            return "No external world changes detected since checkpoint."
        lines = [f"World changes since {self.checkpoint_id}:"]
        for ch in self.changes:
            lines.append(f"- [{ch.kind}:{ch.change_type}] {ch.key} ({ch.detail})")
        return "\n".join(lines)


def diff_world_states(
    checkpoint: WorldStateSnapshot,
    current: WorldStateSnapshot,
) -> WorldDiffReport:
    """Compare checkpoint world state against current world state at resume."""
    changes: list[WorldChange] = []

    for path, old_f in checkpoint.files.items():
        if path not in current.files:
            changes.append(
                WorldChange(
                    kind="file",
                    key=path,
                    change_type="deleted",
                    detail="file removed since checkpoint",
                )
            )
        elif current.files[path].sha256 != old_f.sha256:
            changes.append(
                WorldChange(
                    kind="file",
                    key=path,
                    change_type="modified",
                    detail="content hash changed",
                )
            )
    for path in current.files:
        if path not in checkpoint.files:
            changes.append(
                WorldChange(
                    kind="file",
                    key=path,
                    change_type="added",
                    detail="new file created",
                )
            )

    for url, old_u in checkpoint.urls.items():
        if url not in current.urls:
            changes.append(
                WorldChange(
                    kind="url",
                    key=url,
                    change_type="deleted",
                    detail="url no longer open",
                )
            )
        elif current.urls[url].content_hash != old_u.content_hash:
            changes.append(
                WorldChange(
                    kind="url",
                    key=url,
                    change_type="modified",
                    detail="web page content changed",
                )
            )

    for var, old_v in checkpoint.variables.items():
        if var not in current.variables:
            changes.append(
                WorldChange(
                    kind="variable",
                    key=var,
                    change_type="deleted",
                    detail=f"was {old_v!r}",
                )
            )
        elif current.variables[var] != old_v:
            changes.append(
                WorldChange(
                    kind="variable",
                    key=var,
                    change_type="modified",
                    detail=f"{old_v!r} -> {current.variables[var]!r}",
                )
            )

    return WorldDiffReport(
        checkpoint_id=checkpoint.checkpoint_id,
        resume_id=current.checkpoint_id,
        changes=changes,
    )
