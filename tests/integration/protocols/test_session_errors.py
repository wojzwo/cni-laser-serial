"""Session error propagation, diagnostics and subsequent operations."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from cni_laser_serial import (
    CniCommandRejectedError,
    CniProtocolError,
    CniTimeoutError,
    EnabledState,
)
from cni_laser_serial.protocols.session import FLCWSession
from cni_laser_serial.types import Fields
from tests.helpers.fakes import FakeSerial
from tests.helpers.frames import (
    ACK_ERROR_FRAME,
    ACK_OK_FRAME,
    ACK_UNKNOWN_FRAME,
    GET_ENABLED_BAD_CHECKSUM_FRAME,
    GET_ENABLED_OFF_FRAME,
    GET_ENABLED_REQUEST,
    GET_POWER_ZERO_FRAME,
    SET_ENABLED_OFF_REQUEST,
)


def test_valid_get_returns_domain_value() -> None:
    connection = FLCWSession(connection=FakeSerial(GET_ENABLED_OFF_FRAME))
    assert connection.get(Fields.ENABLED) is EnabledState.OFF


def test_valid_ack_error_raises_rejection() -> None:
    connection = FLCWSession(connection=FakeSerial(ACK_ERROR_FRAME))
    with pytest.raises(CniCommandRejectedError):
        connection.set(Fields.ENABLED, EnabledState.OFF)


def test_timeout_does_not_block_later_get() -> None:
    fake = FakeSerial(GET_ENABLED_OFF_FRAME, b"", GET_ENABLED_OFF_FRAME)
    connection = FLCWSession(connection=fake)
    assert connection.get(Fields.ENABLED) is EnabledState.OFF
    with pytest.raises(CniTimeoutError):
        connection.get(Fields.ENABLED)
    assert connection.get(Fields.ENABLED) is EnabledState.OFF
    assert len(fake.writes) == 3


def test_set_timeout_and_rejection_do_not_block_later_set() -> None:
    fake = FakeSerial(GET_ENABLED_OFF_FRAME, b"", ACK_ERROR_FRAME, ACK_OK_FRAME)
    connection = FLCWSession(connection=fake)
    assert connection.get(Fields.ENABLED) is EnabledState.OFF
    with pytest.raises(CniTimeoutError):
        connection.set(Fields.ENABLED, EnabledState.OFF)
    with pytest.raises(CniCommandRejectedError):
        connection.set(Fields.ENABLED, EnabledState.OFF)
    connection.set(Fields.ENABLED, EnabledState.OFF)


def test_invalid_checksum_does_not_block_followup_set() -> None:
    fake = FakeSerial(
        GET_ENABLED_OFF_FRAME,
        GET_ENABLED_BAD_CHECKSUM_FRAME,
        ACK_OK_FRAME,
    )
    connection = FLCWSession(connection=fake)
    assert connection.get(Fields.ENABLED) is EnabledState.OFF
    with pytest.raises(CniProtocolError, match="checksum"):
        connection.get(Fields.ENABLED)
    connection.set(Fields.ENABLED, EnabledState.OFF)


def test_local_input_validation_does_not_transmit() -> None:
    fake = FakeSerial(GET_ENABLED_OFF_FRAME)
    connection = FLCWSession(connection=fake)
    assert connection.get(Fields.ENABLED) is EnabledState.OFF
    with pytest.raises(ValidationError):
        connection.set(Fields.POWER, 0)
    assert fake.writes == [GET_ENABLED_REQUEST]


def test_invalid_domain_readback_does_not_block_later_get() -> None:
    fake = FakeSerial(
        GET_ENABLED_OFF_FRAME,
        GET_POWER_ZERO_FRAME,
        GET_ENABLED_OFF_FRAME,
    )
    connection = FLCWSession(connection=fake)
    assert connection.get(Fields.ENABLED) is EnabledState.OFF
    with pytest.raises(CniProtocolError, match="Invalid POWER payload"):
        connection.get(Fields.POWER)
    assert connection.get(Fields.ENABLED) is EnabledState.OFF


def test_unknown_ack_raises_protocol_error() -> None:
    fake = FakeSerial(GET_ENABLED_OFF_FRAME, ACK_UNKNOWN_FRAME)
    connection = FLCWSession(connection=fake)
    assert connection.get(Fields.ENABLED) is EnabledState.OFF
    with pytest.raises(CniProtocolError, match="Invalid ACK payload"):
        connection.set(Fields.ENABLED, EnabledState.OFF)


@pytest.mark.parametrize(
    ("response", "diagnostic"),
    [
        (b"", "Frame size byte unavailable"),
        (b"\x41", "Frame size byte unavailable"),
        (b"\x41\x0a\x00", "7 bytes missing"),
        (b"\x41\x07", "smaller than expected 10"),
    ],
)
def test_get_timeout_describes_partial_frame(response: bytes, diagnostic: str) -> None:
    fake = FakeSerial(response)
    connection = FLCWSession(connection=fake)
    with pytest.raises(CniTimeoutError) as error:
        connection.get(Fields.ENABLED)
    assert diagnostic in str(error.value)
    assert f"raw response: {response.hex(' ') or '<empty>'}" in str(error.value)
    assert error.value.partial_response == response
    assert error.value.expected_size == 10
    assert len(fake.writes) == 1
    assert fake.responses == []


def test_set_timeout_describes_larger_declared_frame() -> None:
    response = b"\x41\x0a\x00"
    fake = FakeSerial(response)
    connection = FLCWSession(connection=fake)
    with pytest.raises(CniTimeoutError, match="larger than expected 7") as error:
        connection.set(Fields.ENABLED, EnabledState.OFF)
    assert error.value.partial_response == response
    assert len(fake.writes) == 1


@pytest.mark.parametrize(
    ("response", "diagnostic"),
    [
        (b"\x53\x07", "frame size not trusted"),
        (b"\x41\x09", "Invalid declared frame size 9"),
        (ACK_OK_FRAME, "declared byte count received; frame not validated"),
        (ACK_OK_FRAME + b"\x00", "1 bytes beyond declared size"),
    ],
)
def test_short_unexpected_response_has_timeout_diagnostics(
    response: bytes, diagnostic: str
) -> None:
    fake = FakeSerial(response)
    client = FLCWSession(connection=fake)
    with pytest.raises(CniTimeoutError, match=diagnostic):
        client.get(Fields.ENABLED)
    assert fake.writes == [GET_ENABLED_REQUEST]


@pytest.mark.parametrize("reply", [ACK_OK_FRAME, ACK_ERROR_FRAME, b""])
def test_set_never_sends_hidden_queries(reply: bytes) -> None:
    fake = FakeSerial(reply, GET_ENABLED_OFF_FRAME)
    client = FLCWSession(connection=fake)
    if reply == ACK_OK_FRAME:
        client.set(Fields.ENABLED, EnabledState.OFF)
    else:
        error = CniCommandRejectedError if reply else CniTimeoutError
        with pytest.raises(error):
            client.set(Fields.ENABLED, EnabledState.OFF)
    assert fake.writes == [SET_ENABLED_OFF_REQUEST]
    assert fake.responses == [GET_ENABLED_OFF_FRAME]


def test_value_frame_instead_of_ack_is_rejected_without_second_read() -> None:
    fake = FakeSerial(GET_ENABLED_OFF_FRAME)
    client = FLCWSession(connection=fake)
    with pytest.raises(CniProtocolError):
        client.set(Fields.ENABLED, EnabledState.OFF)
    assert fake.buffer == GET_ENABLED_OFF_FRAME[7:]
    assert len(fake.writes) == 1
