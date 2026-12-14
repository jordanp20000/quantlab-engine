from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class QuantLabResult:
    """Result class for QuantLab SDK calculations."""

    value: Any = field(default=None)
    """The main computed value."""

    interpretation: str = field(default="")
    """Interpretation of the result."""

    assumptions: list[str] = field(default_factory=list)
    """Assumptions made in the calculation."""

    warnings: list[str] = field(default_factory=list)
    """Warnings generated during the calculation."""

    metadata: dict = field(default_factory=dict)
    """Additional metadata."""

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return self.__dict__.copy()
