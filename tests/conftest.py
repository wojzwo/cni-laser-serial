"""Shared test fixtures; no physical serial device is required."""

from __future__ import annotations

import pytest

from cni_laser_serial.protocols import session
from cni_laser_serial.transports import serial as transport_module
from tests.helpers.fakes import FakeClock, FakeOwnedSerial


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> FakeClock:
    fake = FakeClock()
    monkeypatch.setattr(session, "monotonic", fake.monotonic)
    monkeypatch.setattr(session, "sleep", fake.sleep)
    return fake


@pytest.fixture
def owned_port(monkeypatch: pytest.MonkeyPatch) -> FakeOwnedSerial:
    """Provide a fresh fake for code that creates its own pySerial port."""
    fake = FakeOwnedSerial()

    def create_serial(**kwargs: object) -> FakeOwnedSerial:
        fake.constructor_calls.append(kwargs)
        return fake

    monkeypatch.setattr(transport_module.serial, "Serial", create_serial)
    return fake
