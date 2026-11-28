"""Shared software-control API for CNI FL-CW laser devices.

RS-232 compatibility is hardware-verified only for FL-1064-CW-20W.
"""

from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Final

from ...protocols.session import FLCWSession
from ...types import (
    ENABLED_INPUT_ADAPTER,
    POWER_SETTING_ADAPTER,
    EnabledState,
    Fields,
    FLCWState,
    PowerSetting,
)
from .info import FLCWInfo
from .models import FL_XXXX_CW
from .resolver import resolve_laser_spec
from .spec import LaserSpec

DEFAULT_TIMEOUT_S: Final = 2.0


class FLCWLaser:
    """Control an FL-CW laser using an externally managed session and metadata.

    The caller owns the session and must open and close it.
    """

    def __init__(self, session: FLCWSession, spec: LaserSpec | None = None) -> None:
        self._session = session
        resolved = resolve_laser_spec(FL_XXXX_CW if spec is None else spec)
        self._info = FLCWInfo(spec=resolved, port=session.endpoint)

    @property
    def info(self) -> FLCWInfo:
        """Declared specification and configured serial port, if known."""
        return self._info

    def get_enabled(self) -> EnabledState:
        """Read the software-enable field, not measured optical emission."""
        return self._session.get(Fields.ENABLED)

    def set_enabled(self, enabled: bool | EnabledState) -> None:
        """Set the software-enable register or raise on rejection."""
        validated = ENABLED_INPUT_ADAPTER.validate_python(enabled)
        self._session.set(Fields.ENABLED, validated)

    def enable(self) -> None:
        """Request software enable, subject to hardware interlocks."""
        self.set_enabled(True)

    def disable(self) -> None:
        """Request software disable; not a safety-rated shutdown."""
        self.set_enabled(False)

    def get_power(self) -> PowerSetting:
        """Read the raw power field, not measured optical power."""
        return self._session.get(Fields.POWER)

    def set_power(self, value: PowerSetting) -> None:
        """Set power to 1..100 or raise on rejection."""
        self._session.set(Fields.POWER, POWER_SETTING_ADAPTER.validate_python(value))

    def get_state(self) -> FLCWState:
        """Read enable and power sequentially (not an atomic snapshot)."""
        with self._transaction():
            return FLCWState(enabled=self.get_enabled(), power=self.get_power())

    def _transaction(self) -> AbstractContextManager[None]:
        return self._session.transaction()
