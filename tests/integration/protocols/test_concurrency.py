"""Explicit session transactions exclude competing operations."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest

from cni_laser_serial import EnabledState
from cni_laser_serial.protocols.session import FLCWSession
from cni_laser_serial.types import Fields
from tests.helpers.fakes import FakeClock, FakeSerial
from tests.helpers.frames import (
    ACK_OK_FRAME,
    GET_ENABLED_OFF_FRAME,
    GET_ENABLED_REQUEST,
    GET_POWER_ONE_FRAME,
    GET_POWER_REQUEST,
    SET_ENABLED_OFF_REQUEST,
)


def test_explicit_transaction_excludes_concurrent_get(
    monkeypatch: pytest.MonkeyPatch, clock: FakeClock
) -> None:
    fake = FakeSerial(ACK_OK_FRAME, GET_ENABLED_OFF_FRAME, GET_POWER_ONE_FRAME)
    session = FLCWSession(connection=fake)
    waiting = Event()
    release = Event()
    other_started = Event()
    original_read = fake.read

    def blocked_read(size: int) -> bytes:
        if len(fake.writes) == 1 and not waiting.is_set():
            waiting.set()
            if not release.wait(2.0):
                raise AssertionError("Test did not release the first exchange")
        return original_read(size)

    def other_get() -> int:
        other_started.set()
        return session.get(Fields.POWER)

    def write_then_read() -> None:
        with session.transaction():
            session.set(Fields.ENABLED, EnabledState.OFF)
            assert session.get(Fields.ENABLED) is EnabledState.OFF

    monkeypatch.setattr(fake, "read", blocked_read)
    with ThreadPoolExecutor(max_workers=2) as executor:
        write = executor.submit(write_then_read)
        try:
            assert waiting.wait(2.0)
            read = executor.submit(other_get)
            assert other_started.wait(2.0)
            assert fake.writes == [SET_ENABLED_OFF_REQUEST]
        finally:
            release.set()
        write.result(timeout=2.0)
        assert read.result(timeout=2.0) == 1
    assert fake.writes == [
        SET_ENABLED_OFF_REQUEST,
        GET_ENABLED_REQUEST,
        GET_POWER_REQUEST,
    ]
