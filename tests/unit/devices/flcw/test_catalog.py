"""Manufacturer catalog is independent of supported hardware."""

from dataclasses import FrozenInstanceError

import pytest

from cni_laser_serial.devices.flcw import (
    HARDWARE_VERIFIED_MODELS,
    MODEL_FAMILIES,
    LaserFamilySpec,
)


def test_catalog_inventory() -> None:
    expected_wavelengths = {
        488,
        589,
        620,
        976,
        1018,
        1030,
        1040,
        1050,
        1053,
        1060,
        1064,
        1070,
        1080,
        1090,
        1100,
        1120,
        1178,
        1240,
        1270,
        1310,
        1484,
        1550,
        1940,
    }
    assert {family.wavelength_nm for family in MODEL_FAMILIES.values()} == (
        expected_wavelengths
    )
    for name, family in MODEL_FAMILIES.items():
        assert name == family.model == f"FL-{family.wavelength_nm}-CW"
        assert 0 < family.min_rated_power_w <= family.max_rated_power_w
        assert family.datasheet_url.startswith("https://www.cnilaser.com/PDF/")


def test_catalog_is_immutable() -> None:
    family = MODEL_FAMILIES["FL-1064-CW"]
    assert isinstance(family, LaserFamilySpec)
    with pytest.raises(TypeError):
        MODEL_FAMILIES["other"] = family  # type: ignore[index]
    with pytest.raises(FrozenInstanceError):
        family.model = "other"  # type: ignore[misc]


def test_catalog_preserves_ratings_and_shared_datasheets() -> None:
    assert MODEL_FAMILIES["FL-488-CW"].min_rated_power_w == 0.001
    assert MODEL_FAMILIES["FL-1064-CW"].max_rated_power_w == 500.0
    assert (
        MODEL_FAMILIES["FL-1064-CW"].datasheet_url
        == MODEL_FAMILIES["FL-1080-CW"].datasheet_url
    )


def test_verified_configurations_are_not_catalog_families() -> None:
    for name, spec in HARDWARE_VERIFIED_MODELS.items():
        assert name == spec.model
        assert spec.wavelength_nm is not None
        assert spec.rated_output_power_w is not None
        family = MODEL_FAMILIES[f"FL-{spec.wavelength_nm}-CW"]
        assert family.min_rated_power_w <= spec.rated_output_power_w
        assert spec.rated_output_power_w <= family.max_rated_power_w
        assert name not in MODEL_FAMILIES
