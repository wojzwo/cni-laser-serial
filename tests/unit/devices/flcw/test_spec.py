"""Specification parser and independent domain metadata validation."""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from cni_laser_serial import LaserSpec
from cni_laser_serial.devices.flcw import resolve_laser_spec


@pytest.mark.parametrize(
    ("model", "wavelength_nm", "power_w"),
    [
        ("FL-XXXX-CW", None, None),
        ("FL-1064-CW", 1064, None),
        ("FL-1064-CW-20W", 1064, 20.0),
        ("FL-488-CW-250mW", 488, 0.25),
        ("FL-0106-CW-1.5W", 106, 1.5),
        ("FL-1064-CW-unknown", 1064, None),
        ("FL-1064-CW-20W-extra", 1064, None),
        ("FL-1064-CW-0W", 1064, None),
        ("FL-1064-CW-20", 1064, None),
        ("custom-cni-laser", None, None),
        ("MIL-1064-CW-20W", None, None),
    ],
)
def test_partial_model_parsing(
    model: str, wavelength_nm: int | None, power_w: float | None
) -> None:
    spec = resolve_laser_spec(LaserSpec(model=model))
    assert spec.model == model
    assert spec.wavelength_nm == wavelength_nm
    assert spec.rated_output_power_w == power_w


def test_unknown_name_keeps_explicit_parameters() -> None:
    spec = resolve_laser_spec(
        LaserSpec(model="custom-laser", wavelength_nm=780, rated_output_power_w=3)
    )
    assert spec.wavelength_nm == 780
    assert spec.rated_output_power_w == 3.0
    assert type(spec.rated_output_power_w) is float


@pytest.mark.parametrize("name", ["", "  "])
def test_invalid_model_string_is_rejected(name: str) -> None:
    with pytest.raises(ValueError, match="model"):
        LaserSpec(model=name)


@pytest.mark.parametrize("name", [None, 42, True])
def test_model_must_be_string(name: object) -> None:
    with pytest.raises(ValueError, match="model"):
        LaserSpec(model=name)  # type: ignore[arg-type]


def test_long_model_label_is_allowed() -> None:
    name = "custom-" + "x" * 128
    assert LaserSpec(model=name).model == name


@pytest.mark.parametrize("wavelength", [0, -1, True, 1064.5, "1064"])
def test_invalid_explicit_wavelength(wavelength: object) -> None:
    with pytest.raises(ValueError, match="wavelength_nm"):
        LaserSpec(wavelength_nm=wavelength)  # type: ignore[arg-type]


@pytest.mark.parametrize("power", [0, -1, True, float("nan"), float("inf"), "20"])
def test_invalid_explicit_power(power: object) -> None:
    with pytest.raises(ValueError, match="rated_output_power_w"):
        LaserSpec(rated_output_power_w=power)  # type: ignore[arg-type]


def test_spec_is_declarative_until_resolved() -> None:
    spec = LaserSpec(model="FL-1064-CW-20W")
    assert spec.wavelength_nm is None
    assert spec.rated_output_power_w is None


def test_laser_spec_is_frozen_and_uses_slots() -> None:
    spec = LaserSpec()
    assert not hasattr(spec, "__dict__")
    with pytest.raises(FrozenInstanceError):
        spec.model = "other"  # type: ignore[misc]


def test_spec_normalizes_model_before_parsing() -> None:
    spec = resolve_laser_spec(LaserSpec(model="  FL-1064-CW-20W  "))
    assert spec.model == "FL-1064-CW-20W"
    assert spec.wavelength_nm == 1064
    assert spec.rated_output_power_w == 20.0
