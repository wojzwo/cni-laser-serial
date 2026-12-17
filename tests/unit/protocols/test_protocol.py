"""Canonical CNI GET/SET frame and domain-codec regressions."""

from __future__ import annotations

import pytest

from cni_laser_serial.exceptions import CniProtocolError
from cni_laser_serial.protocols.commands import GET, SET
from cni_laser_serial.protocols.common import StartCode, checksum
from cni_laser_serial.protocols.data import ACK_CODEC, AckMessage, ChannelCode
from cni_laser_serial.types import EnabledState
from tests.helpers.frames import (
    ACK_ERROR_FRAME,
    ACK_OK_FRAME,
    GET_ENABLED_OFF_FRAME,
    GET_ENABLED_ON_FRAME,
    GET_ENABLED_REQUEST,
    GET_POWER_MAX_FRAME,
    GET_POWER_ONE_FRAME,
    GET_POWER_REQUEST,
    GET_POWER_THREE_FRAME,
    GET_POWER_TWO_FRAME,
    SET_ENABLED_OFF_REQUEST,
    SET_ENABLED_ON_REQUEST,
    SET_POWER_MAX_REQUEST,
    SET_POWER_ONE_REQUEST,
)


@pytest.mark.parametrize(
    "value,expected",
    [
        (EnabledState.OFF, SET_ENABLED_OFF_REQUEST),
        (EnabledState.ON, SET_ENABLED_ON_REQUEST),
    ],
)
def test_set_enabled(value: EnabledState, expected: bytes) -> None:
    assert (
        SET.encode_frame_from_data(
            ChannelCode.ENABLED.codec.encode(value),
            ChannelCode.ENABLED,
            StartCode.REQUEST,
        )
        == expected
    )


@pytest.mark.parametrize(
    "value,expected",
    [(1, SET_POWER_ONE_REQUEST), (100, SET_POWER_MAX_REQUEST)],
)
def test_set_power(value: int, expected: bytes) -> None:
    assert (
        SET.encode_frame_from_data(
            ChannelCode.POWER.codec.encode(value), ChannelCode.POWER, StartCode.REQUEST
        )
        == expected
    )


@pytest.mark.parametrize(
    "channel,expected",
    [
        (ChannelCode.ENABLED, GET_ENABLED_REQUEST),
        (ChannelCode.POWER, GET_POWER_REQUEST),
    ],
)
def test_get_requests(channel: ChannelCode, expected: bytes) -> None:
    assert GET.encode_frame_from_data(bytes(4), channel, StartCode.REQUEST) == expected


@pytest.mark.parametrize("state", [EnabledState.OFF, EnabledState.ON])
def test_decode_enabled_response(state: EnabledState) -> None:
    response = (
        GET_ENABLED_OFF_FRAME if state is EnabledState.OFF else GET_ENABLED_ON_FRAME
    )
    assert (
        ChannelCode.ENABLED.codec.decode(
            GET.decode_frame(response, ChannelCode.ENABLED, StartCode.RESPONSE).data
        )
        is state
    )


@pytest.mark.parametrize(
    "power,response",
    [
        (1, GET_POWER_ONE_FRAME),
        (2, GET_POWER_TWO_FRAME),
        (3, GET_POWER_THREE_FRAME),
        (100, GET_POWER_MAX_FRAME),
    ],
)
def test_decode_power_response(power: int, response: bytes) -> None:
    assert (
        ChannelCode.POWER.codec.decode(
            GET.decode_frame(response, ChannelCode.POWER, StartCode.RESPONSE).data
        )
        == power
    )


@pytest.mark.parametrize("power", [0, 101, 1234])
def test_power_decode_rejects_outside_specification(power: int) -> None:
    with pytest.raises(CniProtocolError, match="Invalid POWER payload"):
        ChannelCode.POWER.codec.decode(power.to_bytes(4, "big"))


@pytest.mark.parametrize("power", [0, 101, 1234])
def test_power_constructor_rejects_outside_specification(power: int) -> None:
    with pytest.raises(ValueError):
        ChannelCode.POWER.codec.encode(power)


@pytest.mark.parametrize("channel", [True, -1, 256, 1.5, 2])
def test_command_rejects_invalid_channel(channel: object) -> None:
    with pytest.raises((ValueError, TypeError)):
        GET.encode_frame_from_data(bytes(4), channel, StartCode.REQUEST)  # type: ignore[arg-type]


@pytest.mark.parametrize("payload", [b"", b"\x00", bytes(5)])
def test_reject_incorrect_request_payload_size(payload: bytes) -> None:
    with pytest.raises(ValueError, match="data"):
        GET.encode_frame_from_data(payload, ChannelCode.ENABLED, StartCode.REQUEST)


@pytest.mark.parametrize("index", [0, 1, 2, 3, 8, 9])
def test_get_rejects_corrupt_response(index: int) -> None:
    frame = bytearray(GET_ENABLED_ON_FRAME)
    frame[index] ^= 1
    with pytest.raises(CniProtocolError):
        GET.decode_frame(bytes(frame), ChannelCode.ENABLED, StartCode.RESPONSE)


def test_ack_response_success_and_rejection() -> None:
    assert ACK_CODEC.decode(
        SET.decode_frame(ACK_OK_FRAME, ChannelCode.ENABLED, StartCode.RESPONSE).data
    ).is_success
    assert not ACK_CODEC.decode(
        SET.decode_frame(ACK_ERROR_FRAME, ChannelCode.ENABLED, StartCode.RESPONSE).data
    ).is_success
    assert bytes(AckMessage.OK) == b"OK!"
    assert AckMessage.ERROR.text == "ERR"


@pytest.mark.parametrize("ack", [b"", b"ERR1", b"OK", b"BAD"])
def test_unknown_ack_is_protocol_error(ack: bytes) -> None:
    with pytest.raises(CniProtocolError):
        ACK_CODEC.decode(ack)


def test_checksum_is_low_byte() -> None:
    assert checksum(bytes.fromhex("FF 02")) == 1


def test_generic_frame_operations_are_direction_neutral() -> None:
    data = bytes.fromhex("00 00 00 01")
    for direction in StartCode:
        frame = GET.encode_frame_from_data(data, ChannelCode.POWER, direction)
        decoded = GET.decode_frame(frame, ChannelCode.POWER, direction)
        assert decoded.data == data
        assert GET.bind_frame_decoder(ChannelCode.POWER, direction)(frame) == decoded
    ack = SET.encode_frame_from_data(b"OK!", ChannelCode.POWER, StartCode.RESPONSE)
    assert ack == ACK_OK_FRAME
    assert SET.decode_frame(ack, ChannelCode.POWER, StartCode.RESPONSE).data == b"OK!"
