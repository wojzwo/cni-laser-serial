"""Published FL-CW family ratings; not a protocol compatibility registry."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

CATALOG_SOURCE: Final = "https://www.cnilaser.com/CW-Fiber-Laser.htm"
_DATASHEET_BASE: Final = "https://www.cnilaser.com/PDF/"


@dataclass(frozen=True, slots=True)
class LaserFamilySpec:
    """Nominal configurations listed in the overview, not an operating range."""

    model: str
    wavelength_nm: int
    min_rated_power_w: float
    max_rated_power_w: float
    datasheet_url: str


def _family(
    wavelength_nm: int,
    min_power_w: float,
    max_power_w: float,
    datasheet: str,
) -> LaserFamilySpec:
    return LaserFamilySpec(
        model=f"FL-{wavelength_nm}-CW",
        wavelength_nm=wavelength_nm,
        min_rated_power_w=min_power_w,
        max_rated_power_w=max_power_w,
        datasheet_url=_DATASHEET_BASE + datasheet,
    )


# Ratings follow the overview; see docs/models.md for conflicting PDF minima.
MODEL_FAMILIES: Final[Mapping[str, LaserFamilySpec]] = MappingProxyType(
    {
        family.model: family
        for family in (
            _family(488, 0.001, 0.1, "FL-488-CW.pdf"),
            _family(589, 0.001, 0.5, "FL-589-CW.pdf"),
            _family(620, 0.001, 0.5, "FL-620-CW.pdf"),
            _family(976, 1.0, 2.0, "FL-976-CW.pdf"),
            _family(1018, 1.0, 10.0, "FL-1xxx-CW.pdf"),
            _family(1030, 1.0, 100.0, "FL-1030-CW.pdf"),
            _family(1040, 1.0, 100.0, "FL-1xxx-CW.pdf"),
            _family(1050, 1.0, 100.0, "FL-1xxx-CW.pdf"),
            _family(1053, 1.0, 200.0, "FL-1xxx-CW.pdf"),
            _family(1060, 1.0, 200.0, "FL-1xxx-CW.pdf"),
            _family(1064, 1.0, 500.0, "FL-10xx-CW.pdf"),
            _family(1070, 1.0, 200.0, "FL-1xxx-CW.pdf"),
            _family(1080, 1.0, 500.0, "FL-10xx-CW.pdf"),
            _family(1090, 1.0, 20.0, "FL-1xxx-CW.pdf"),
            _family(1100, 1.0, 10.0, "FL-1xxx-CW.pdf"),
            _family(1120, 1.0, 20.0, "FL-1120-CW.pdf"),
            _family(1178, 1.0, 10.0, "FL-1178-CW.pdf"),
            _family(1240, 1.0, 15.0, "FL-1240-CW.pdf"),
            _family(1270, 1.0, 1.0, "FL-1270-CW.pdf"),
            _family(1310, 1.0, 5.0, "FL-1310-CW.pdf"),
            _family(1484, 1.0, 10.0, "FL-1484-CW.pdf"),
            _family(1550, 1.0, 20.0, "FL-1550-CW.pdf"),
            _family(1940, 1.0, 100.0, "FL-1940-CW.pdf"),
        )
    }
)
