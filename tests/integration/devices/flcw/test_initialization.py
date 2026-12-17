"""Offline initialization: read-only probe and preflight-gated register OFF."""

from __future__ import annotations

import pytest

from cni_laser_serial import (
    CniCommandRejectedError,
    CniInitializationError,
    CniProtocolError,
    CniTimeoutError,
    EnabledState,
    FLCWState,
    initialize_device,
    open_device,
)
from cni_laser_serial.protocols.session import GET_AFTER_SET_DELAY_S
from tests.helpers.devices import make_device
from tests.helpers.fakes import FakeClock, FakeSerial
from tests.helpers.frames import (
    ACK_ERROR_FRAME,
    ACK_OK_FRAME,
    GET_ENABLED_BAD_CHECKSUM_FRAME,
    GET_ENABLED_INVALID_VALUE_FRAME,
    GET_ENABLED_OFF_FRAME,
    GET_ENABLED_ON_FRAME,
    GET_ENABLED_REQUEST,
    GET_POWER_ONE_FRAME,
    GET_POWER_REQUEST,
    SET_ENABLED_OFF_REQUEST,
    SET_POWER_ONE_REQUEST,
)


def test_probe_reads_enabled_and_power_without_writing(clock: FakeClock) -> None:
    fake = FakeSerial(GET_ENABLED_ON_FRAME, GET_POWER_ONE_FRAME)
    state = make_device(fake).get_state()
    assert state == FLCWState(enabled=EnabledState.ON, power=1)
    assert fake.writes == [GET_ENABLED_REQUEST, GET_POWER_REQUEST]
    assert clock.waits == []


def test_safe_initialization_preflights_before_any_set(clock: FakeClock) -> None:
    fake = FakeSerial(
        GET_ENABLED_ON_FRAME,
        ACK_OK_FRAME,
        ACK_OK_FRAME,
        GET_ENABLED_OFF_FRAME,
        GET_POWER_ONE_FRAME,
    )
    state = initialize_device(make_device(fake))
    assert state == FLCWState(enabled=EnabledState.OFF, power=1)
    assert fake.writes == [
        GET_ENABLED_REQUEST,
        SET_ENABLED_OFF_REQUEST,
        SET_POWER_ONE_REQUEST,
        GET_ENABLED_REQUEST,
        GET_POWER_REQUEST,
    ]
    assert clock.waits == [GET_AFTER_SET_DELAY_S]


@pytest.mark.parametrize(
    "first_response",
    [
        b"",
        GET_ENABLED_INVALID_VALUE_FRAME,
        GET_POWER_ONE_FRAME,
        GET_ENABLED_BAD_CHECKSUM_FRAME,
    ],
)
def test_safe_initialization_never_sets_when_preflight_fails(
    first_response: bytes, clock: FakeClock
) -> None:
    fake = FakeSerial(first_response, ACK_OK_FRAME, ACK_OK_FRAME)
    with pytest.raises(CniInitializationError) as error:
        initialize_device(make_device(fake))
    assert isinstance(error.value.__cause__, (CniTimeoutError, CniProtocolError))
    assert str(error.value.__cause__) in str(error.value)
    assert fake.writes == [GET_ENABLED_REQUEST]
    assert clock.waits == []


def test_safe_initialization_stops_when_disable_is_rejected(clock: FakeClock) -> None:
    fake = FakeSerial(GET_ENABLED_ON_FRAME, ACK_ERROR_FRAME, ACK_OK_FRAME)
    with pytest.raises(CniInitializationError, match="disable") as error:
        initialize_device(make_device(fake))
    assert isinstance(error.value.__cause__, CniCommandRejectedError)
    assert str(error.value.__cause__) in str(error.value)
    assert fake.writes == [GET_ENABLED_REQUEST, SET_ENABLED_OFF_REQUEST]


def test_safe_initialization_stops_when_power_setting_is_rejected(
    clock: FakeClock,
) -> None:
    fake = FakeSerial(GET_ENABLED_ON_FRAME, ACK_OK_FRAME, ACK_ERROR_FRAME)
    with pytest.raises(CniInitializationError, match="power") as error:
        initialize_device(make_device(fake))
    assert isinstance(error.value.__cause__, CniCommandRejectedError)
    assert str(error.value.__cause__) in str(error.value)
    assert fake.writes == [
        GET_ENABLED_REQUEST,
        SET_ENABLED_OFF_REQUEST,
        SET_POWER_ONE_REQUEST,
    ]


def test_safe_initialization_verifies_register_readback(clock: FakeClock) -> None:
    fake = FakeSerial(
        GET_ENABLED_ON_FRAME,
        ACK_OK_FRAME,
        ACK_OK_FRAME,
        GET_ENABLED_ON_FRAME,
        GET_POWER_ONE_FRAME,
    )
    with pytest.raises(CniInitializationError, match="confirm.*power=1"):
        initialize_device(make_device(fake))


def test_open_device_probe_is_explicit(clock: FakeClock) -> None:
    fake = FakeSerial(GET_ENABLED_OFF_FRAME, GET_POWER_ONE_FRAME)
    with open_device(connection=fake) as laser:
        assert fake.writes == []
        assert laser.get_state() == FLCWState(enabled=EnabledState.OFF, power=1)
    assert fake.writes == [GET_ENABLED_REQUEST, GET_POWER_REQUEST]


def test_open_device_initialization_is_explicit(clock: FakeClock) -> None:
    fake = FakeSerial(b"", ACK_OK_FRAME)
    with open_device(connection=fake) as laser:
        assert fake.writes == []
        with pytest.raises(CniInitializationError):
            initialize_device(laser)
    assert fake.writes == [GET_ENABLED_REQUEST]
