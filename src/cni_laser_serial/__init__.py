"""Unofficial Python control of CNI FL-CW serial laser controllers."""

from .devices.factory import open_device
from .devices.flcw import (
    FL_1064_CW_20W,
    FL_XXXX_CW,
    FLCWInfo,
    FLCWLaser,
    LaserSpec,
    initialize_device,
)
from .exceptions import (
    CniCommandRejectedError,
    CniInitializationError,
    CniLaserError,
    CniProtocolError,
    CniTimeoutError,
    CniTransportError,
)
from .types import EnabledState, FLCWState, PowerSetting

__all__ = [
    "FL_1064_CW_20W",
    "FL_XXXX_CW",
    "CniCommandRejectedError",
    "CniInitializationError",
    "CniLaserError",
    "CniProtocolError",
    "CniTimeoutError",
    "CniTransportError",
    "EnabledState",
    "FLCWInfo",
    "FLCWLaser",
    "FLCWState",
    "LaserSpec",
    "PowerSetting",
    "initialize_device",
    "open_device",
]
