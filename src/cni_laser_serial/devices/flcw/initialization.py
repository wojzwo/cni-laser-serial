"""Explicit, optional controller initialization after opening a session."""

from __future__ import annotations

from ...exceptions import CniCommandRejectedError, CniInitializationError, CniLaserError
from ...types import POWER_SETTING_MIN, EnabledState, FLCWState
from .device import FLCWLaser


def initialize_device(device: FLCWLaser) -> FLCWState:
    """Explicitly request software OFF and minimum power, then verify registers.

    First verify communication with GET ENABLED. No SET is sent if the
    initial read fails. This is not a safety-rated optical shutdown.
    """
    with device._transaction():
        try:
            device.get_enabled()

            try:
                device.set_enabled(EnabledState.OFF)
            except CniCommandRejectedError as exc:
                raise CniInitializationError(
                    f"Controller rejected software disable: {exc}"
                ) from exc
            try:
                device.set_power(POWER_SETTING_MIN)
            except CniCommandRejectedError as exc:
                raise CniInitializationError(
                    f"Controller rejected minimum power setting: {exc}"
                ) from exc

            state = device.get_state()
            if (
                state.enabled is not EnabledState.OFF
                or state.power != POWER_SETTING_MIN
            ):
                raise CniInitializationError(
                    "Controller did not confirm requested register state: "
                    f"enabled={state.enabled!r}, power={state.power}"
                )
            return state
        except CniLaserError as exc:
            if isinstance(exc, CniInitializationError):
                raise
            raise CniInitializationError(
                f"Controller initialization communication failed: {exc}"
            ) from exc
