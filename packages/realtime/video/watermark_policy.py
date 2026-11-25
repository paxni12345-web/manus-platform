"""AI-generated media watermark policy enforcing export provenance metadata."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from packages.contracts.realtime import RenderJob


@dataclass(frozen=True, slots=True)
class WatermarkMetadata:
    """Provenance watermark metadata attached to AI-generated/edited exports."""

    ai_generated: bool = True
    generator: str = "manus-realtime-video"
    label: str = "AI-Generated Media (Manus)"
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_ffmpeg_metadata_args(self) -> list[str]:
        """Return safe FFmpeg -metadata key=value arguments."""
        return [
            "-metadata",
            f"comment={self.label}",
            "-metadata",
            f"ai_generated={'true' if self.ai_generated else 'false'}",
            "-metadata",
            f"generator={self.generator}",
        ]


class WatermarkPolicy:
    """Enforces Rule #17: every exported AI video carries watermark metadata."""

    def attach(
        self,
        job: RenderJob,
        *,
        generator: str = "manus-realtime-video",
    ) -> tuple[RenderJob, WatermarkMetadata]:
        """Mark RenderJob ai_watermarked=True and return WatermarkMetadata."""
        updated = job.model_copy(update={"ai_watermarked": True})
        meta = WatermarkMetadata(ai_generated=True, generator=generator)
        return updated, meta

    def verify_export(self, job: RenderJob, meta: WatermarkMetadata | None) -> None:
        """Raise PermissionError if export lacks AI watermark flag or metadata."""
        if not job.ai_watermarked or meta is None or not meta.ai_generated:
            raise PermissionError(
                "Export rejected: AI-generated watermark metadata is required"
            )
