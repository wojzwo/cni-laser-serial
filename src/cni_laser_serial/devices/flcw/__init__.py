"""FL-CW family: device, specification, catalog and initialization."""

from ...types import FLCWState
from .catalog import MODEL_FAMILIES, LaserFamilySpec
from .device import FLCWLaser
from .info import FLCWInfo
from .initialization import initialize_device
from .models import (
    FL_1064_CW_20W,
    FL_XXXX_CW,
    HARDWARE_VERIFIED_MODELS,
)
from .resolver import resolve_laser_spec
from .spec import LaserSpec

__all__ = [
    "FL_1064_CW_20W",
    "FL_XXXX_CW",
    "HARDWARE_VERIFIED_MODELS",
    "MODEL_FAMILIES",
    "FLCWInfo",
    "FLCWLaser",
    "FLCWState",
    "LaserFamilySpec",
    "LaserSpec",
    "initialize_device",
    "resolve_laser_spec",
]
