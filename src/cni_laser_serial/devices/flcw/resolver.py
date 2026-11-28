"""Resolve nominal metadata without performing device I/O."""

from dataclasses import replace

from .spec import LaserSpec, _parse_model


def resolve_laser_spec(spec: LaserSpec) -> LaserSpec:
    """Fill missing nominal metadata from recognized model-name fragments."""
    if not isinstance(spec, LaserSpec):
        raise TypeError("spec must be a LaserSpec")
    wavelength, power = _parse_model(spec.model)

    resolved_wavelength = (
        spec.wavelength_nm if spec.wavelength_nm is not None else wavelength
    )
    resolved_power = (
        spec.rated_output_power_w if spec.rated_output_power_w is not None else power
    )

    if (resolved_wavelength, resolved_power) == (
        spec.wavelength_nm,
        spec.rated_output_power_w,
    ):
        return spec
    return replace(
        spec,
        wavelength_nm=resolved_wavelength,
        rated_output_power_w=resolved_power,
    )
