"""Declared FL-CW model presets and hardware verification reference."""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from .spec import LaserSpec

FL_XXXX_CW: Final[LaserSpec] = LaserSpec()

FL_1064_CW_20W: Final[LaserSpec] = LaserSpec(
    model="FL-1064-CW-20W",
    wavelength_nm=1064,
    rated_output_power_w=20.0,
)

HARDWARE_VERIFIED_MODELS: Final[Mapping[str, LaserSpec]] = MappingProxyType(
    {FL_1064_CW_20W.model: FL_1064_CW_20W}
)
