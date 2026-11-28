"""Canonical CNI GET/SET frame and domain-codec regressions."""

from __future__ import annotations

import pytest

from cni_laser_serial.exceptions import CniProtocolError
from cni_laser_serial.protocols.commands import GET, SET
from cni_laser_serial.protocols.common import StartCode, checksum
from cni_laser_serial.protocols.data import ACK_CODEC, AckMessage, ChannelCode
from cni_laser_serial.types import EnabledState
from tests.helpers.frames import ACK_ERROR_FRAME, ACK_OK_FRAME


@pytest.mark.parametrize(
    "value,expected",
    [
        (EnabledState.OFF, "53 0A 00 01 00 00 00 00 5E 0D"),
        (EnabledState.ON, "53 0A 00 01 00 00 00 01 5F 0D"),
    ],
)
def test_set_enabled(value: EnabledState, expected: str) -> None:
    assert SET.encode_frame_from_data(
        ChannelCode.ENABLED.codec.encode(value), ChannelCode.ENABLED, StartCode.REQUEST
    ) == bytes.fromhex(expected)


@pytest.mark.parametrize(
    "value,expected",
    [(1, "53 0A 01 01 00 00 00 01 60 0D"), (100, "53 0A 01 01 00 00 00 64 C3 0D")],
)
def test_set_power(value: int, expected: str) -> None:
    assert SET.encode_frame_from_data(
        ChannelCode.POWER.codec.encode(value), ChannelCode.POWER, StartCode.REQUEST
    ) == bytes.fromhex(expected)


@pytest.mark.parametrize(
    "channel,expected",
    [
        (ChannelCode.ENABLED, "53 0A 00 00 00 00 00 00 5D 0D"),
        (ChannelCode.POWER, "53 0A 01 00 00 00 00 00 5E 0D"),
    ],
)
def test_get_requests(channel: ChannelCode, expected: str) -> None:
    assert GET.encode_frame_from_data(
        bytes(4), channel, StartCode.REQUEST
    ) == bytes.fromhex(expected)


@pytest.mark.parametrize("state", [EnabledState.OFF, EnabledState.ON])
def test_decode_enabled_response(state: EnabledState) -> None:
    response = bytes.fromhex(
        "41 0A 00 00 00 00 00 00 4B 0D"
        if state is EnabledState.OFF
        else "41 0A 00 00 00 00 00 01 4C 0D"
    )
    assert (
        ChannelCode.ENABLED.codec.decode(
            GET.decode_frame(response, ChannelCode.ENABLED, StartCode.RESPONSE).data
        )
        is state
    )


@pytest.mark.parametrize("power", [1, 2, 3, 100])
def test_decode_power_response(power: int) -> None:
    from cni_laser_serial.protocols.frame import ValueFrame, ValueHeader

    response = bytes(
        ValueFrame.from_parts(
            ValueHeader.decode(bytes.fromhex("41 0A 01 00")), power.to_bytes(4, "big")
        )
    )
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
    frame = bytearray(bytes.fromhex("41 0A 00 00 00 00 00 01 4C 0D"))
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
