"""Prepared queries, typed channels, and frame integration."""

from __future__ import annotations

from typing import assert_type

import pytest

from cni_laser_serial.core.query import PreparedQuery
from cni_laser_serial.exceptions import (
    CniCommandRejectedError,
    CniLaserError,
    CniProtocolError,
)
from cni_laser_serial.protocols.commands import (
    GET,
    SET,
    GenericCommand,
    GetCommand,
    SetCommand,
)
from cni_laser_serial.protocols.common import (
    ACK_FRAME_DATA_SIZE,
    VALUE_FRAME_DATA_SIZE,
    CommandCode,
    StartCode,
    checksum,
)
from cni_laser_serial.protocols.data import AckMessage, ChannelCode
from cni_laser_serial.protocols.frame import (
    ACK_FRAME_HEADER_SIZE,
    ACK_FRAME_SIZE,
    VALUE_FRAME_HEADER_SIZE,
    VALUE_FRAME_SIZE,
    AckFrame,
    MessageParams,
    ValueFrame,
    ValueHeader,
)
from cni_laser_serial.types import EnabledState, Fields
from tests.helpers.frames import (
    ACK_ERROR_FRAME,
    ACK_OK_FRAME,
    GET_ENABLED_ON_FRAME,
    GET_POWER_ONE_FRAME,
    GET_POWER_ZERO_FRAME,
)


def test_declared_layouts_match_wire_format() -> None:
    assert VALUE_FRAME_SIZE == VALUE_FRAME_HEADER_SIZE + VALUE_FRAME_DATA_SIZE + 2
    assert ACK_FRAME_SIZE == ACK_FRAME_HEADER_SIZE + ACK_FRAME_DATA_SIZE + 2
    assert ChannelCode.from_field(Fields.POWER) is ChannelCode.POWER
    assert ChannelCode.from_field(Fields.ENABLED) is ChannelCode.ENABLED
    assert GET.frame_types[StartCode.REQUEST] is ValueFrame
    assert SET.frame_types[StartCode.REQUEST] is ValueFrame
    assert GET.frame_types[StartCode.RESPONSE] is ValueFrame
    assert SET.frame_types[StartCode.RESPONSE] is AckFrame


def test_prepared_get_tracks_response_contract() -> None:
    query = GetCommand(Fields.POWER).prepare_query(None)
    assert isinstance(query, PreparedQuery)
    assert query.request == bytes.fromhex("53 0A 01 00 00 00 00 00 5E 0D")
    assert query.response_size == ValueFrame.byte_size()
    response = bytes.fromhex("41 0A 01 00 00 00 00 64 B0 0D")
    assert query.decode_response(response) == 100


def test_set_requires_explicit_payload() -> None:
    with pytest.raises(TypeError):
        SetCommand(Fields.POWER).prepare_query()  # type: ignore[call-arg]


def test_custom_get_payload_is_preserved() -> None:
    data = bytes.fromhex("01 02 03 04")
    request = GET.encode_frame_from_data(data, ChannelCode.POWER, StartCode.REQUEST)
    assert request[4:8] == data


@pytest.mark.parametrize("state", [0, 1])
def test_prepared_set_matches_wire_examples(state: int) -> None:
    query = SetCommand(Fields.ENABLED).prepare_query(EnabledState(state))
    assert query.response_size == AckFrame.byte_size()
    assert query.request == bytes.fromhex(
        "53 0A 00 01 00 00 00 00 5E 0D"
        if state == 0
        else "53 0A 00 01 00 00 00 01 5F 0D"
    )


def test_standalone_frame() -> None:
    params = MessageParams(
        start_code=StartCode.RESPONSE,
        channel_code=ChannelCode.POWER,
        command_code=CommandCode.SET,
    )
    frame = AckFrame.from_params(params, b"OK!")
    assert bytes(frame) == bytes.fromhex("41 07 4F 4B 21 03 0D")
    assert AckFrame.decode(bytes(frame)).header == frame.header


def test_wrong_channel_rejected() -> None:
    query = GetCommand(Fields.ENABLED).prepare_query(None)
    unexpected = bytes(
        ValueFrame.from_parts(
            ValueHeader.decode(bytes.fromhex("41 0A 01 00")), (1).to_bytes(4, "big")
        )
    )
    with pytest.raises(CniProtocolError, match="Unexpected frame header"):
        query.decode_response(unexpected)


@pytest.mark.parametrize(
    "response",
    [
        bytes.fromhex("41 07 4F 4B 21 03"),
        bytes.fromhex("41 07 4F 4B 21 00 0D"),
        bytes.fromhex("41 07 4F 4B 21 03 00"),
        bytes.fromhex("41 08 4F 4B 21 04 0D"),
    ],
)
def test_invalid_ack_frame_rejected(response: bytes) -> None:
    query = SetCommand(Fields.POWER).prepare_query(100)
    with pytest.raises(CniProtocolError):
        query.decode_response(response)


def test_ack_rejects_valid_frame_with_wrong_start() -> None:
    query = SetCommand(Fields.POWER).prepare_query(1)
    wrong_start = bytes.fromhex("53 07 4F 4B 21 15 0D")
    assert AckFrame.decode(wrong_start).data == b"OK!"
    with pytest.raises(CniProtocolError, match="Unexpected frame header"):
        query.decode_response(wrong_start)


def test_get_rejects_valid_frame_with_wrong_command() -> None:
    query = GetCommand(Fields.POWER).prepare_query(None)
    wrong_command = bytes.fromhex("41 0A 01 01 00 00 00 01 4E 0D")
    assert ValueFrame.decode(wrong_command).data == bytes.fromhex("00 00 00 01")
    with pytest.raises(CniProtocolError, match="Unexpected frame header"):
        query.decode_response(wrong_command)


def test_checksum_matches_manual() -> None:
    assert checksum(bytes.fromhex("FF 02")) == 1


def test_command_frame_types_are_immutable_snapshot() -> None:
    frame_types: dict[StartCode, type[ValueFrame | AckFrame]] = {
        StartCode.REQUEST: ValueFrame,
        StartCode.RESPONSE: AckFrame,
    }
    command = GenericCommand(CommandCode.SET, frame_types)
    frame_types[StartCode.RESPONSE] = ValueFrame
    assert command.frame_types[StartCode.RESPONSE] is AckFrame
    with pytest.raises(TypeError):
        command.frame_types[StartCode.RESPONSE] = ValueFrame  # type: ignore[index]
    with pytest.raises(ValueError, match="request and response"):
        GenericCommand(CommandCode.GET, {StartCode.REQUEST: ValueFrame})


def test_typed_get_decodes_domain_values() -> None:
    power = GetCommand(Fields.POWER).prepare_query(None)
    enabled = GetCommand(Fields.ENABLED).prepare_query(None)
    assert power.request == bytes.fromhex("53 0A 01 00 00 00 00 00 5E 0D")
    assert power.response_size == ValueFrame.byte_size()
    assert assert_type(power.decode_response(GET_POWER_ONE_FRAME), int) == 1
    assert (
        assert_type(enabled.decode_response(GET_ENABLED_ON_FRAME), EnabledState)
        is EnabledState.ON
    )
    with pytest.raises(CniProtocolError, match="Invalid POWER payload"):
        power.decode_response(GET_POWER_ZERO_FRAME)
    with pytest.raises(CniProtocolError, match="Unexpected frame header"):
        power.decode_response(GET_ENABLED_ON_FRAME)


def test_prepared_value_decoders_do_not_rebuild_headers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    power = GetCommand(Fields.POWER).prepare_query(None)
    enabled = SetCommand(Fields.ENABLED).prepare_query(EnabledState.ON)

    def unexpected_header(*args: object, **kwargs: object) -> None:
        pytest.fail("Prepared decoder must reuse the bound response header")

    monkeypatch.setattr(ValueFrame, "encode_header", unexpected_header)
    monkeypatch.setattr(AckFrame, "encode_header", unexpected_header)
    assert power.decode_response(GET_POWER_ONE_FRAME) == 1
    enabled.decode_response(ACK_OK_FRAME)
    with pytest.raises(CniCommandRejectedError):
        enabled.decode_response(ACK_ERROR_FRAME)
    with pytest.raises(CniProtocolError, match="Invalid POWER payload"):
        power.decode_response(GET_POWER_ZERO_FRAME)


def test_typed_set_requires_successful_ack() -> None:
    command = SetCommand(Fields.POWER)
    query = command.prepare_query(100)
    assert query.request == bytes.fromhex("53 0A 01 01 00 00 00 64 C3 0D")
    assert query.response_size == AckFrame.byte_size()
    assert_type(query, PreparedQuery[None])
    query.decode_response(ACK_OK_FRAME)
    with pytest.raises(CniCommandRejectedError, match="ERR") as rejected:
        query.decode_response(ACK_ERROR_FRAME)
    assert isinstance(rejected.value, CniLaserError)
    assert not isinstance(rejected.value, CniProtocolError)
    with pytest.raises(CniProtocolError, match="Invalid ACK payload") as malformed:
        query.decode_response(bytes.fromhex("41 07 4E 4F 21 06 0D"))
    assert not isinstance(malformed.value, CniCommandRejectedError)
    with pytest.raises(ValueError):
        command.prepare_query(0)


def test_frames_resolve_codecs_from_wire_channel() -> None:
    power_params = MessageParams(
        start_code=StartCode.RESPONSE,
        channel_code=ChannelCode.POWER,
        command_code=CommandCode.GET,
    )
    enabled_params = MessageParams(
        start_code=StartCode.RESPONSE,
        channel_code=ChannelCode.ENABLED,
        command_code=CommandCode.GET,
    )
    assert ValueFrame.from_value(power_params, 1).to_value() == 1
    assert (
        ValueFrame.from_value(enabled_params, EnabledState.ON).to_value()
        is EnabledState.ON
    )
    with pytest.raises(ValueError):
        ValueFrame.from_value(power_params, EnabledState.ON)
    with pytest.raises(ValueError):
        ValueFrame.from_value(enabled_params, 1)
    assert AckFrame.from_value(power_params, AckMessage.OK).to_value() is AckMessage.OK


def test_direct_typed_commands_share_query_decoder() -> None:
    get = GetCommand(Fields.POWER)
    set_ = SetCommand(Fields.POWER)
    assert get.encode_request() == get.prepare_query(None).request
    assert set_.encode_request(1) == set_.prepare_query(1).request
    assert assert_type(get.decode_response(GET_POWER_ONE_FRAME), int) == 1
    set_.decode_response(ACK_OK_FRAME)
    with pytest.raises(CniCommandRejectedError):
        set_.decode_response(ACK_ERROR_FRAME)
