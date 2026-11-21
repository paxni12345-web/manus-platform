"""Image inspection, aspect-ratio scaling, compression, and alt-text helper.

Callers: docgen/common/validators, docgen/pptx, docgen/docx, docgen/pdf.
Constraints: Pure-Python header parsing for PNG/JPEG/GIF; optional Pillow resize.
"""

from __future__ import annotations

import io
import struct
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ImageInfo:
    """Basic dimensions and format extracted from an image header."""

    format: str
    width: int
    height: int
    size_bytes: int

    @property
    def aspect_ratio(self) -> float:
        """Return width / height aspect ratio."""
        return self.width / self.height if self.height else 1.0


@dataclass(frozen=True, slots=True)
class PreparedImage:
    """Normalized image payload ready for embedding in a document."""

    data: bytes
    format: str
    width: int
    height: int
    alt_text: str
    resized: bool = False


def inspect_image_bytes(data: bytes) -> ImageInfo:
    """Parse width, height, and format from PNG, JPEG, or GIF bytes."""
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", data[16:24])
        return ImageInfo(format="png", width=w, height=h, size_bytes=len(data))
    if len(data) >= 10 and data[:6] in (b"GIF87a", b"GIF89a"):
        w, h = struct.unpack("<HH", data[6:10])
        return ImageInfo(format="gif", width=w, height=h, size_bytes=len(data))
    if len(data) >= 4 and data[:2] == b"\xff\xd8":
        idx = 2
        while idx + 4 < len(data):
            if data[idx] != 0xFF:
                break
            marker = data[idx + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                if idx + 9 <= len(data):
                    h, w = struct.unpack(">HH", data[idx + 5 : idx + 9])
                    return ImageInfo(
                        format="jpeg", width=w, height=h, size_bytes=len(data)
                    )
                break
            if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                idx += 2
                continue
            seg_len = struct.unpack(">H", data[idx + 2 : idx + 4])[0]
            if seg_len < 2:
                break
            idx += 2 + seg_len
        raise ValueError("Could not locate SOF frame in JPEG bytes")
    raise ValueError("Unsupported or corrupted image bytes")


def compute_scaled_size(
    width: int, height: int, max_width: int, max_height: int
) -> tuple[int, int]:
    """Scale (width, height) proportionally to fit within (max_width, max_height)."""
    if width <= 0 or height <= 0:
        raise ValueError("Image dimensions must be positive")
    if width <= max_width and height <= max_height:
        return width, height
    scale = min(max_width / width, max_height / height)
    return max(1, round(width * scale)), max(1, round(height * scale))


def prepare_image(
    source: bytes | Path,
    *,
    max_width: int = 1920,
    max_height: int = 1080,
    quality: int = 85,
    alt_text: str = "",
) -> PreparedImage:
    """Inspect and optionally downscale/compress an image for document embedding."""
    raw = source.read_bytes() if isinstance(source, Path) else source
    info = inspect_image_bytes(raw)
    target_w, target_h = compute_scaled_size(
        info.width, info.height, max_width, max_height
    )
    resized = (target_w, target_h) != (info.width, info.height)

    out_bytes = raw
    if resized:
        try:
            from PIL import Image  # type: ignore[import-not-found]

            with Image.open(io.BytesIO(raw)) as img:
                scaled = img.resize((target_w, target_h))
                buf = io.BytesIO()
                fmt = "JPEG" if info.format == "jpeg" else "PNG"
                scaled.save(buf, format=fmt, quality=quality, optimize=True)
                out_bytes = buf.getvalue()
        except ImportError:
            pass

    return PreparedImage(
        data=out_bytes,
        format=info.format,
        width=target_w,
        height=target_h,
        alt_text=alt_text.strip(),
        resized=resized,
    )
