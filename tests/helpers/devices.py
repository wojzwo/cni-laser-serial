"""Small helpers for offline tests of the laser device API."""

from __future__ import annotations

from cni_laser_serial import FLCWLaser, LaserSpec
from cni_laser_serial.protocols.session import FLCWSession

from .fakes import FakeSerial


def make_device(connection: FakeSerial) -> FLCWLaser:
    """Build a device around an injected fake port without opening hardware."""
    return FLCWLaser(FLCWSession(connection=connection), LaserSpec())
