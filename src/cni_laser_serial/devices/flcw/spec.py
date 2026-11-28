"""Immutable, user-declared laser specifications and partial model-name parsing.

The model label is not queried from the controller, and parsing it does not
establish protocol compatibility with an unverified laser model.
"""

from __future__ import annotations

import re
from math import isfinite
from typing import Annotated, Final

from pydantic import ConfigDict, Field, StringConstraints
from pydantic.dataclasses import dataclass

from ...core.validation import PlainInt

_DEFAULT_MODEL: Final = "FL-XXXX-CW"
MILLIWATTS_PER_WATT: Final = 1000

_MODEL_PREFIX: Final = re.compile(r"^FL-(?P<wavelength>[0-9]{3,4})-CW(?=$|-)")
_POWER_SUFFIX: Final = re.compile(r"^-(?P<power>[0-9]+(?:\.[0-9]+)?)(?P<unit>mW|W)$")


def _parse_model(model: str) -> tuple[int | None, float | None]:
    """Extract independently usable wavelength and rated-power candidates."""
    prefix = _MODEL_PREFIX.match(model)
    if prefix is None:
        return None, None

    parsed_wavelength = int(prefix.group("wavelength"))
    wavelength = parsed_wavelength if parsed_wavelength > 0 else None

    suffix = _POWER_SUFFIX.fullmatch(model[prefix.end() :])
    if suffix is None:
        return wavelength, None

    power = float(suffix.group("power"))
    if suffix.group("unit") == "mW":
        power /= MILLIWATTS_PER_WATT
    return wavelength, power if isfinite(power) and power > 0 else None


ModelName = Annotated[
    str,
    StringConstraints(strict=True, strip_whitespace=True, min_length=1),
]
Wavelength = Annotated[PlainInt, Field(gt=0)]
RatedPower = Annotated[float, Field(strict=True, gt=0, allow_inf_nan=False)]


@dataclass(
    frozen=True,
    slots=True,
    config=ConfigDict(strict=True, extra="forbid", validate_default=True),
)
class LaserSpec:
    """Declared model and optional nominal wavelength and output power."""

    model: ModelName = _DEFAULT_MODEL
    wavelength_nm: Wavelength | None = None
    rated_output_power_w: RatedPower | None = None
