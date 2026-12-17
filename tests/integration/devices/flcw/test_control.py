"""Offline FL-CW device API tests; CLI tests are deferred separately."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from cni_laser_serial import (
    CniCommandRejectedError,
    CniProtocolError,
    EnabledState,
    FLCWLaser,
    FLCWState,
    LaserSpec,
)
from cni_laser_serial.protocols.session import FLCWSession
from cni_laser_serial.types import Fields
from tests.helpers.devices import make_device
from tests.helpers.fakes import FakeSerial
from tests.helpers.frames import (
    ACK_ERROR_FRAME,
    ACK_OK_FRAME,
    GET_ENABLED_INVALID_VALUE_FRAME,
    GET_ENABLED_OFF_FRAME,
    GET_ENABLED_REQUEST,
    GET_POWER_ONE_FRAME,
    GET_POWER_REQUEST,
    GET_POWER_TWO_FRAME,
    GET_POWER_ZERO_FRAME,
    SET_ENABLED_OFF_REQUEST,
    SET_ENABLED_ON_REQUEST,
    SET_POWER_ONE_REQUEST,
    SET_POWER_TWO_REQUEST,
)


def test_controller_get_state() -> None:
    fake = FakeSerial(GET_ENABLED_OFF_FRAME, GET_POWER_ONE_FRAME)
    state = make_device(fake).get_state()
    assert state == FLCWState(enabled=EnabledState.OFF, power=1)
    assert fake.writes == [GET_ENABLED_REQUEST, GET_POWER_REQUEST]


def test_controller_get_power() -> None:
    fake = FakeSerial(GET_POWER_TWO_FRAME)
    assert make_device(fake).get_power() == 2


@pytest.mark.parametrize(
    ("power", "expected"),
    [
        (1, SET_POWER_ONE_REQUEST),
        (2, SET_POWER_TWO_REQUEST),
    ],
)
def test_controller_set_power(power: int, expected: bytes) -> None:
    fake = FakeSerial(ACK_OK_FRAME)
    make_device(fake).set_power(power)
    assert fake.writes == [expected]


def test_controller_enable_and_disable() -> None:
    off = FakeSerial(ACK_OK_FRAME)
    on = FakeSerial(ACK_OK_FRAME)
    make_device(off).disable()
    make_device(on).enable()
    assert off.writes == [SET_ENABLED_OFF_REQUEST]
    assert on.writes == [SET_ENABLED_ON_REQUEST]


def test_controller_error_ack_raises() -> None:
    with pytest.raises(CniCommandRejectedError):
        make_device(FakeSerial(ACK_ERROR_FRAME)).disable()


def test_controller_missing_reply_raises_timeout() -> None:
    with pytest.raises(TimeoutError):
        make_device(FakeSerial(b"")).get_enabled()


def test_controller_rejects_invalid_state_readback() -> None:
    fake = FakeSerial(GET_ENABLED_INVALID_VALUE_FRAME)
    with pytest.raises(ValueError):
        make_device(fake).get_enabled()


def test_controller_rejects_zero_power_readback() -> None:
    fake = FakeSerial(GET_POWER_ZERO_FRAME)
    with pytest.raises(CniProtocolError):
        make_device(fake).get_power()


def test_invalid_enabled_input_does_not_transmit() -> None:
    fake = FakeSerial(ACK_OK_FRAME)
    with pytest.raises(ValidationError):
        make_device(fake).set_enabled(1)  # type: ignore[arg-type]
    assert fake.writes == []


def test_invalid_power_input_does_not_transmit() -> None:
    fake = FakeSerial(ACK_OK_FRAME)
    with pytest.raises(ValueError, match="integer"):
        make_device(fake).set_power(True)  # type: ignore[arg-type]
    assert fake.writes == []


def test_set_enabled_accepts_boolean_and_enabled_state() -> None:
    on = FakeSerial(ACK_OK_FRAME)
    make_device(on).set_enabled(True)
    assert on.writes == [SET_ENABLED_ON_REQUEST]

    off = FakeSerial(ACK_OK_FRAME)
    make_device(off).set_enabled(EnabledState.OFF)
    assert off.writes == [SET_ENABLED_OFF_REQUEST]


def test_session_type_and_device_api_use_the_same_connection() -> None:
    fake = FakeSerial(ACK_OK_FRAME)
    connection = FLCWSession(connection=fake)
    FLCWLaser(connection, LaserSpec()).enable()
    assert fake.writes == [SET_ENABLED_ON_REQUEST]


@pytest.fixture
def device_spy(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[FLCWLaser, list[tuple[object, object]]]:
    session = FLCWSession(connection=FakeSerial())
    calls: list[tuple[object, object]] = []
    monkeypatch.setattr(
        session,
        "set",
        lambda field, value: calls.append((field, value)),
    )
    return FLCWLaser(session, LaserSpec()), calls


@pytest.mark.parametrize("value", [0, 101, True])
def test_device_rejects_power_before_delegating_to_session(
    device_spy: tuple[FLCWLaser, list[tuple[object, object]]], value: int
) -> None:
    laser, calls = device_spy
    with pytest.raises(ValidationError):
        laser.set_power(value)
    assert calls == []


def test_device_rejects_enabled_before_delegating_to_session(
    device_spy: tuple[FLCWLaser, list[tuple[object, object]]],
) -> None:
    laser, calls = device_spy
    with pytest.raises(ValidationError):
        laser.set_enabled(1)  # type: ignore[arg-type]
    assert calls == []


def test_device_normalizes_values_before_delegating_to_session(
    device_spy: tuple[FLCWLaser, list[tuple[object, object]]],
) -> None:
    laser, calls = device_spy
    with pytest.raises(ValidationError):
        laser.set_power(0)
    assert calls == []
    laser.set_power(42)
    laser.set_enabled(True)
    assert calls == [(Fields.POWER, 42), (Fields.ENABLED, EnabledState.ON)]
    assert calls[1][1] is EnabledState.ON
