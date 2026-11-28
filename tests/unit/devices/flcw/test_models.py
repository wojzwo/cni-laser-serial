"""Offline catalog resolution and declared device metadata."""

from dataclasses import FrozenInstanceError

import pytest

from cni_laser_serial import (
    FL_1064_CW_20W,
    FL_XXXX_CW,
    FLCWLaser,
    LaserSpec,
    open_device,
)
from cni_laser_serial.devices import flcw
from cni_laser_serial.devices.flcw import HARDWARE_VERIFIED_MODELS
from cni_laser_serial.devices.flcw.resolver import resolve_laser_spec
from cni_laser_serial.protocols.session import FLCWSession
from tests.helpers.fakes import FakeSerial

KNOWN_SPEC = FL_1064_CW_20W


def test_family_exports_resolver() -> None:
    assert flcw.resolve_laser_spec is resolve_laser_spec


def test_registered_model_is_specification_data() -> None:
    assert isinstance(KNOWN_SPEC, LaserSpec)
    assert HARDWARE_VERIFIED_MODELS["FL-1064-CW-20W"] is KNOWN_SPEC
    assert KNOWN_SPEC.wavelength_nm == 1064
    assert KNOWN_SPEC.rated_output_power_w == 20.0
    with pytest.raises(TypeError):
        HARDWARE_VERIFIED_MODELS["other"] = LaserSpec()  # type: ignore[index]
    with pytest.raises(FrozenInstanceError):
        KNOWN_SPEC.model = "other"  # type: ignore[misc]


def test_verified_model_spec_is_prepared_before_device_creation() -> None:
    with open_device(model="FL-1064-CW-20W", connection=FakeSerial()) as laser:
        assert isinstance(laser, FLCWLaser)
        assert laser.info.spec == KNOWN_SPEC


def test_unknown_model_uses_generic_device_with_partial_model_metadata() -> None:
    spec = LaserSpec(model="FL-1080-CW-50W")
    laser = FLCWLaser(FLCWSession(connection=FakeSerial()), spec)
    assert isinstance(laser, FLCWLaser)
    assert laser.info.spec.model == spec.model
    assert laser.info.spec.wavelength_nm == 1080
    assert laser.info.spec.rated_output_power_w == 50.0
    assert laser.info.spec.model not in HARDWARE_VERIFIED_MODELS


def test_base_uses_explicit_default_model_specification() -> None:
    with open_device(connection=FakeSerial()) as laser:
        assert laser.info.spec == LaserSpec(model="FL-XXXX-CW")


@pytest.mark.parametrize(
    ("wavelength", "power", "expected_wavelength", "expected_power"),
    [(None, 19.5, 1064, 19.5), (1065, None, 1065, 20.0)],
)
def test_explicit_nominal_metadata_overrides_model_name(
    wavelength: int | None,
    power: float | None,
    expected_wavelength: int,
    expected_power: float,
) -> None:
    spec = resolve_laser_spec(
        LaserSpec(
            model=KNOWN_SPEC.model,
            wavelength_nm=wavelength,
            rated_output_power_w=power,
        )
    )
    assert spec.wavelength_nm == expected_wavelength
    assert spec.rated_output_power_w == expected_power
    assert spec != KNOWN_SPEC
    assert resolve_laser_spec(spec) == spec


def test_matching_explicit_metadata_resolves_to_verified_spec() -> None:
    spec = LaserSpec(model=KNOWN_SPEC.model, rated_output_power_w=20.0)
    assert resolve_laser_spec(spec) == KNOWN_SPEC


def test_catalog_resolution_is_idempotent() -> None:
    assert resolve_laser_spec(KNOWN_SPEC) == KNOWN_SPEC


def test_unknown_spec_infers_only_missing_fields() -> None:
    spec = resolve_laser_spec(LaserSpec(model="FL-488-CW-250mW", wavelength_nm=490))
    assert spec.wavelength_nm == 490
    assert spec.rated_output_power_w == 0.25


def test_explicit_metadata_precedes_model_name() -> None:
    spec = LaserSpec(
        model="FL-1064-CW-20W",
        wavelength_nm=1065,
        rated_output_power_w=19.5,
    )
    assert resolve_laser_spec(spec) == spec


def test_verified_match_is_metadata_only() -> None:
    session = FLCWSession(connection=FakeSerial())
    assert FLCWLaser(session, FL_1064_CW_20W).info.matches_verified_model
    assert not FLCWLaser(session, FL_XXXX_CW).info.matches_verified_model
    modified = LaserSpec(model=KNOWN_SPEC.model, rated_output_power_w=19.5)
    assert not FLCWLaser(session, modified).info.matches_verified_model
    other_wavelength = LaserSpec(model=KNOWN_SPEC.model, wavelength_nm=1065)
    assert not FLCWLaser(session, other_wavelength).info.matches_verified_model
    unknown = LaserSpec(model="FL-1550-CW-10W")
    assert not FLCWLaser(session, unknown).info.matches_verified_model
