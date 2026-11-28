"""Offline typed session and SET-response-to-GET recovery timing tests."""

from __future__ import annotations

from typing import cast

import pytest
from pydantic import ValidationError

from cni_laser_serial import (
    CniCommandRejectedError,
    CniLaserError,
    CniProtocolError,
    CniTimeoutError,
    EnabledState,
)
from cni_laser_serial.protocols import session
from cni_laser_serial.types import Fields
from tests.helpers.devices import make_device
from tests.helpers.fakes import FakeClock, FakeSerial
from tests.helpers.frames import (
    ACK_ERROR_FRAME,
    ACK_OK_FRAME,
    ACK_UNKNOWN_FRAME,
    GET_ENABLED_OFF_FRAME,
    GET_ENABLED_ON_FRAME,
    GET_ENABLED_REQUEST,
    GET_POWER_ONE_FRAME,
    GET_POWER_ZERO_FRAME,
    SET_ENABLED_OFF_REQUEST,
    SET_ENABLED_ON_REQUEST,
)


def test_get_after_set_waits_for_controller_recovery(clock: FakeClock) -> None:
    fake = FakeSerial(ACK_OK_FRAME, GET_ENABLED_ON_FRAME)
    laser = make_device(fake)
    laser.enable()
    assert laser.get_enabled() is EnabledState.ON
    assert clock.waits == [session.GET_AFTER_SET_DELAY_S]
    assert fake.writes == [
        SET_ENABLED_ON_REQUEST,
        GET_ENABLED_REQUEST,
    ]


def test_get_after_set_waits_only_for_remaining_interval(clock: FakeClock) -> None:
    fake = FakeSerial(ACK_OK_FRAME, GET_POWER_ONE_FRAME)
    laser = make_device(fake)
    laser.set_power(1)
    clock.now += 0.2
    assert laser.get_power() == 1
    assert clock.waits == [pytest.approx(0.3)]


def test_get_after_set_has_no_wait_when_settled(clock: FakeClock) -> None:
    fake = FakeSerial(ACK_OK_FRAME, GET_ENABLED_OFF_FRAME)
    laser = make_device(fake)
    laser.disable()
    clock.now += 0.6
    assert laser.get_enabled() is EnabledState.OFF
    assert clock.waits == []


def test_back_to_back_sets_do_not_wait(clock: FakeClock) -> None:
    fake = FakeSerial(ACK_OK_FRAME, ACK_OK_FRAME)
    laser = make_device(fake)
    laser.enable()
    laser.disable()
    assert clock.waits == []
    assert fake.writes == [SET_ENABLED_ON_REQUEST, SET_ENABLED_OFF_REQUEST]


def test_two_gets_have_no_read_delay(clock: FakeClock) -> None:
    fake = FakeSerial(GET_ENABLED_OFF_FRAME, GET_POWER_ONE_FRAME)
    laser = make_device(fake)
    status = laser.get_state()
    assert status.enabled is EnabledState.OFF
    assert status.power == 1
    assert clock.waits == []


def test_get_after_two_sets_waits_from_latest_success(clock: FakeClock) -> None:
    fake = FakeSerial(
        ACK_OK_FRAME,
        ACK_OK_FRAME,
        GET_POWER_ONE_FRAME,
    )
    with session.FLCWSession(connection=fake) as connection:
        connection.set(Fields.POWER, 1)
        clock.now += 0.3
        connection.set(Fields.ENABLED, EnabledState.ON)
        clock.now += 0.2
        assert connection.get(Fields.POWER) == 1
    assert clock.waits == [pytest.approx(0.3)]


def test_error_ack_raises_without_new_delay(clock: FakeClock) -> None:
    fake = FakeSerial(ACK_ERROR_FRAME, GET_ENABLED_OFF_FRAME)
    laser = make_device(fake)
    with pytest.raises(CniCommandRejectedError, match="rejected SET"):
        laser.set_enabled(EnabledState.ON)
    assert laser.get_enabled() is EnabledState.OFF
    assert clock.waits == []


def test_error_ack_does_not_erase_previous_success_marker(clock: FakeClock) -> None:
    fake = FakeSerial(
        ACK_OK_FRAME,
        ACK_ERROR_FRAME,
        GET_ENABLED_ON_FRAME,
    )
    laser = make_device(fake)
    laser.set_power(1)
    clock.now += 0.2
    with pytest.raises(CniCommandRejectedError):
        laser.disable()
    assert laser.get_enabled() is EnabledState.ON
    assert clock.waits == [pytest.approx(0.3)]


def test_unknown_ack_raises_protocol_error(clock: FakeClock) -> None:
    # Preserve the frame structure and checksum while making the ACK unknown.
    fake = FakeSerial(ACK_UNKNOWN_FRAME)
    laser = make_device(fake)
    with pytest.raises(ValueError, match="Invalid ACK payload"):
        laser.enable()
    assert clock.waits == []


@pytest.mark.parametrize("data", [b"", b"\x00", bytes(5)])
def test_invalid_set_value_is_rejected_before_transmission(data: bytes) -> None:
    fake = FakeSerial(ACK_OK_FRAME)
    with (
        session.FLCWSession(connection=fake) as connection,
        pytest.raises(ValueError),
    ):
        connection.set(Fields.ENABLED, cast(EnabledState, data))
    assert fake.writes == []
    assert fake.reset_calls == 0


def test_get_power_rejects_zero_register_readback() -> None:
    fake = FakeSerial(GET_POWER_ZERO_FRAME)
    with pytest.raises(CniProtocolError, match="Invalid POWER payload"):
        session.FLCWSession(connection=fake).get(Fields.POWER)


def test_get_throws_on_bad_checksum() -> None:
    fake = FakeSerial(bytes.fromhex("41 0A 01 00 00 00 00 01 00 0D"))
    with pytest.raises(ValueError, match="checksum"):
        session.FLCWSession(connection=fake).get(Fields.POWER)


@pytest.mark.parametrize("response", [b"", ACK_UNKNOWN_FRAME])
def test_uncertain_set_delays_next_get(clock: FakeClock, response: bytes) -> None:
    fake = FakeSerial(response, GET_ENABLED_OFF_FRAME)
    connection = session.FLCWSession(connection=fake)
    with pytest.raises(CniLaserError):
        connection.set(Fields.ENABLED, EnabledState.ON)
    clock.now += 0.2
    assert connection.get(Fields.ENABLED) is EnabledState.OFF
    assert clock.waits == [pytest.approx(0.3)]


def test_uncertain_set_does_not_delay_followup_set(clock: FakeClock) -> None:
    fake = FakeSerial(b"", ACK_OK_FRAME)
    connection = session.FLCWSession(connection=fake)
    with pytest.raises(CniTimeoutError):
        connection.set(Fields.ENABLED, EnabledState.ON)
    connection.set(Fields.ENABLED, EnabledState.OFF)
    assert clock.waits == []


def test_local_set_validation_does_not_start_recovery_interval(
    clock: FakeClock,
) -> None:
    fake = FakeSerial(GET_ENABLED_OFF_FRAME)
    connection = session.FLCWSession(connection=fake)
    with pytest.raises(ValueError):
        connection.set(Fields.POWER, 0)
    assert connection.get(Fields.ENABLED) is EnabledState.OFF
    assert clock.waits == []


@pytest.mark.parametrize("response", [ACK_OK_FRAME, b""])
def test_session_lifecycle_preserves_timing(clock: FakeClock, response: bytes) -> None:
    fake = FakeSerial(response, GET_ENABLED_OFF_FRAME)
    connection = session.FLCWSession(connection=fake)
    with connection:
        if response == ACK_OK_FRAME:
            connection.set(Fields.ENABLED, EnabledState.OFF)
        else:
            with pytest.raises(CniTimeoutError):
                connection.set(Fields.ENABLED, EnabledState.OFF)
    clock.now += 0.2
    connection.open()
    assert connection.get(Fields.ENABLED) is EnabledState.OFF
    assert clock.waits == [pytest.approx(0.3)]


def test_interrupted_set_retains_get_guard(
    clock: FakeClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeSerial(ACK_OK_FRAME, GET_ENABLED_OFF_FRAME)
    client = session.FLCWSession(connection=fake)

    def interrupted(size: int) -> bytes:
        raise KeyboardInterrupt

    with monkeypatch.context() as context:
        context.setattr(fake, "read", interrupted)
        with pytest.raises(KeyboardInterrupt):
            client.set(Fields.ENABLED, EnabledState.OFF)
    assert client.get(Fields.ENABLED) is EnabledState.OFF
    assert clock.waits == [session.GET_AFTER_SET_DELAY_S]


@pytest.mark.parametrize(
    ("port", "timeout", "error_type"),
    [
        pytest.param("  ", 1.0, "string_too_short", id="blank-port"),
        pytest.param("COM7", float("nan"), "finite_number", id="nonfinite-timeout"),
    ],
)
def test_session_validates_owned_configuration(
    port: str, timeout: float, error_type: str
) -> None:
    with pytest.raises(ValidationError) as error:
        session.FLCWSession(port=port, timeout=timeout)
    assert error.value.errors()[0]["type"] == error_type
