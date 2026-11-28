"""Domain values and settings for CNI FL-CW laser controllers."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Annotated, Final, Self

from pydantic import BeforeValidator, ConfigDict, TypeAdapter
from pydantic import Field as PydanticField

from .core.fields import Field
from .core.validation import PlainInt

POWER_SETTING_MIN: Final = 1
POWER_SETTING_MAX: Final = 100

PowerSetting = Annotated[
    PlainInt,
    PydanticField(ge=POWER_SETTING_MIN, le=POWER_SETTING_MAX),
]
POWER_SETTING_ADAPTER: TypeAdapter[PowerSetting] = TypeAdapter(
    PowerSetting, config=ConfigDict(strict=True)
)


class EnabledState(IntEnum):
    """Software enable field, not measured optical emission."""

    OFF = 0
    ON = 1

    @classmethod
    def from_int(cls, value: int) -> Self:
        """Convert a plain wire integer to its canonical state."""
        if type(value) is not int:
            raise ValueError("Expected a plain integer")
        return cls(value)

    @classmethod
    def from_bool(cls, value: bool) -> Self:
        """Convert a boolean without accepting integers as booleans."""
        if type(value) is not bool:
            raise ValueError("Expected a boolean")
        return cls(int(value))

    def to_int(self) -> int:
        return int(self)

    def to_bool(self) -> bool:
        return self is EnabledState.ON


ENABLED_STATE_ADAPTER: TypeAdapter[EnabledState] = TypeAdapter(
    EnabledState, config=ConfigDict(strict=True)
)


def _normalize_enabled_input(value: object) -> object:
    if isinstance(value, bool):
        return EnabledState.from_bool(value)
    return value


EnabledInput = Annotated[EnabledState, BeforeValidator(_normalize_enabled_input)]
ENABLED_INPUT_ADAPTER: TypeAdapter[EnabledState] = TypeAdapter(
    EnabledInput, config=ConfigDict(strict=True)
)


@dataclass(frozen=True, slots=True)
class FLCWState:
    """Two sequential register reads, not measured optical emission."""

    enabled: EnabledState
    power: PowerSetting


class Fields:
    """Canonical field identities accepted by the controller session."""

    ENABLED: Final[Field[EnabledState]] = Field("enabled")
    POWER: Final[Field[PowerSetting]] = Field("power")
