"""Supported import surfaces and family catalog contracts."""

from typing import assert_type

import cni_laser_serial
from cni_laser_serial.devices.factory import open_device
from cni_laser_serial.devices.flcw import (
    FLCWInfo,
    FLCWLaser,
    LaserSpec,
    initialize_device,
)
from cni_laser_serial.protocols.session import FLCWSession
from cni_laser_serial.transports import SerialConnection, SerialTransport
from tests.helpers.fakes import FakeSerial
from tests.helpers.frames import ACK_ERROR_FRAME, GET_ENABLED_ON_FRAME


def test_convenience_exports_refer_to_family_definitions() -> None:
    assert cni_laser_serial.FLCWLaser is FLCWLaser
    assert cni_laser_serial.LaserSpec is LaserSpec
    assert cni_laser_serial.open_device is open_device
    assert cni_laser_serial.initialize_device is initialize_device
    assert cni_laser_serial.FLCWInfo is FLCWInfo


def test_advanced_transport_exports_are_usable() -> None:
    connection: SerialConnection = FakeSerial()
    transport = SerialTransport(connection=connection)
    assert transport.endpoint is None


def test_device_propagates_command_rejection() -> None:
    import pytest

    connection = FakeSerial(GET_ENABLED_ON_FRAME, ACK_ERROR_FRAME)
    session = FLCWSession(connection=connection)
    device = FLCWLaser(session, LaserSpec(model="FL-1064-CW-20W"))
    assert (
        assert_type(device.get_enabled(), cni_laser_serial.EnabledState)
        is cni_laser_serial.EnabledState.ON
    )
    with pytest.raises(cni_laser_serial.CniCommandRejectedError):
        device.disable()


def test_root_exports_domain_types_from_their_owner() -> None:
    from cni_laser_serial.types import FLCWState, PowerSetting

    assert cni_laser_serial.FLCWState is FLCWState
    assert cni_laser_serial.PowerSetting is PowerSetting
    assert len(cni_laser_serial.__all__) == len(set(cni_laser_serial.__all__))
    assert all(hasattr(cni_laser_serial, name) for name in cni_laser_serial.__all__)
