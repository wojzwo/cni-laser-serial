"""Validated domain values and immutable device state snapshots."""

from dataclasses import FrozenInstanceError
from enum import IntEnum

import pytest
from pydantic import ValidationError

from cni_laser_serial import EnabledState, FLCWState
from cni_laser_serial.types import (
    ENABLED_INPUT_ADAPTER,
    ENABLED_STATE_ADAPTER,
    POWER_SETTING_ADAPTER,
)


def test_domain_type_constructors_and_validate() -> None:
    assert POWER_SETTING_ADAPTER.validate_python(17) == 17
    assert EnabledState.from_bool(True) is EnabledState.ON
    assert EnabledState.from_int(0) is EnabledState.OFF


@pytest.mark.parametrize("value", [0, 101, -1])
def test_power_value_rejects_out_of_range(value: int) -> None:
    with pytest.raises(ValidationError):
        POWER_SETTING_ADAPTER.validate_python(value)


@pytest.mark.parametrize("value", [1.2, True, "5", None])
def test_power_value_rejects_other_types(value: object) -> None:
    with pytest.raises(ValidationError):
        POWER_SETTING_ADAPTER.validate_python(value)


def test_power_validator_accepts_boundary_values() -> None:
    assert POWER_SETTING_ADAPTER.validate_python(1) == 1
    assert POWER_SETTING_ADAPTER.validate_python(100) == 100


def test_enum_conversion_rejects_invalid_values() -> None:
    with pytest.raises(ValueError):
        EnabledState.from_int(2)


@pytest.mark.parametrize("value", [True, 1, 1.0, "1", None])
def test_enabled_adapter_requires_exact_enum(value: object) -> None:
    with pytest.raises(ValidationError):
        ENABLED_STATE_ADAPTER.validate_python(value)


def test_flcw_state_is_frozen_and_uses_slots() -> None:
    state = FLCWState(enabled=EnabledState.OFF, power=1)
    assert state.enabled is EnabledState.OFF
    assert state.power == 1
    assert not hasattr(state, "__dict__")
    with pytest.raises(FrozenInstanceError):
        state.power = 2  # type: ignore[misc]


class _OtherInteger(IntEnum):
    ONE = 1


def test_power_rejects_integer_subclasses() -> None:
    with pytest.raises(ValidationError):
        POWER_SETTING_ADAPTER.validate_python(_OtherInteger.ONE)
    with pytest.raises(ValidationError):
        POWER_SETTING_ADAPTER.validate_python(EnabledState.ON)


@pytest.mark.parametrize("state", list(EnabledState))
def test_enabled_representations_round_trip(state: EnabledState) -> None:
    assert type(state.to_int()) is int
    assert type(state.to_bool()) is bool
    assert EnabledState.from_int(state.to_int()) is state
    assert EnabledState.from_bool(state.to_bool()) is state
    assert state.to_bool() is (state is EnabledState.ON)


def test_enabled_conversions_do_not_mix_representations() -> None:
    from typing import cast

    with pytest.raises(ValueError):
        EnabledState.from_int(True)
    with pytest.raises(ValueError):
        EnabledState.from_int(EnabledState.ON)
    with pytest.raises(ValueError):
        EnabledState.from_bool(cast(bool, 1))


@pytest.mark.parametrize("value", [True, False, EnabledState.ON, EnabledState.OFF])
def test_enabled_input_normalizes_to_enum(value: bool | EnabledState) -> None:
    expected = EnabledState.from_bool(value) if isinstance(value, bool) else value
    assert ENABLED_INPUT_ADAPTER.validate_python(value) is expected


@pytest.mark.parametrize("value", [0, 1, 1.0, "1", None])
def test_enabled_input_rejects_noncanonical_representations(value: object) -> None:
    with pytest.raises(ValidationError):
        ENABLED_INPUT_ADAPTER.validate_python(value)
