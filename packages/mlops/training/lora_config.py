"""LoRA and QLoRA adapter configuration."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LoraConfig:
    """Validated LoRA / QLoRA configuration."""

    r: int = 16
    alpha: int = 32
    dropout: float = 0.05
    target_modules: tuple[str, ...] = ("q_proj", "v_proj")
    quant_bits: int | None = None

    def __post_init__(self) -> None:
        if self.r <= 0:
            raise ValueError(f"LoRA rank r must be positive, got {self.r}")
        if self.alpha <= 0:
            raise ValueError(f"LoRA alpha must be positive, got {self.alpha}")
        if not 0.0 <= self.dropout < 1.0:
            raise ValueError(f"dropout must be in [0, 1), got {self.dropout}")
        if self.quant_bits not in (None, 4, 8):
            raise ValueError(f"quant_bits must be None, 4, or 8; got {self.quant_bits}")

    @property
    def is_qlora(self) -> bool:
        """Return True when 4-bit or 8-bit quantization is enabled."""
        return self.quant_bits is not None


def build_qlora_config(
    *,
    r: int = 16,
    alpha: int = 32,
    quant_bits: int = 4,
) -> LoraConfig:
    """Construct a validated QLoRA configuration."""
    return LoraConfig(r=r, alpha=alpha, quant_bits=quant_bits)
