"""Declared laser specification and configured communication endpoint."""

from dataclasses import dataclass

from .models import HARDWARE_VERIFIED_MODELS
from .spec import LaserSpec


@dataclass(frozen=True, slots=True)
class FLCWInfo:
    """Immutable metadata, not an identification or hardware-state readback."""

    spec: LaserSpec
    port: str | None

    @property
    def matches_verified_model(self) -> bool:
        """Whether nominal metadata matches a tested model, not this physical unit."""
        return self.spec == HARDWARE_VERIFIED_MODELS.get(self.spec.model)
