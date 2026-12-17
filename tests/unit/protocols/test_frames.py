"""Wire compatibility and validation for the canonical frame models."""

from __future__ import annotations

import pytest
from pydantic import TypeAdapter, ValidationError

from cni_laser_serial.core.binary import TypedBytes
from cni_laser_serial.exceptions import CniProtocolError
from cni_laser_serial.protocols.common import (
    AckData,
    CommandCode,
    EndCode,
    FrameSize,
    StartCode,
    ValueData,
)
from cni_laser_serial.protocols.data import ChannelCode
from cni_laser_serial.protocols.frame import (
    AckFrame,
    AckHeader,
    Frame,
    FrameFooter,
    FrameHeader,
    MessageParams,
    ValueFrame,
    ValueHeader,
)
from tests.helpers.frames import (
    ACK_BAD_SIZE_FRAME,
    ACK_ERROR_FRAME,
    ACK_OK_FRAME,
    GET_POWER_ONE_FRAME,
)

_VALUE_HEADER_RAW = GET_POWER_ONE_FRAME[:4]
_ACK_HEADER_RAW = ACK_OK_FRAME[:2]
_VALUE_FOOTER_RAW = GET_POWER_ONE_FRAME[-2:]


def _params() -> MessageParams:
    return MessageParams(
        start_code=StartCode.RESPONSE,
        channel_code=ChannelCode.POWER,
        command_code=CommandCode.GET,
    )


def test_layouts() -> None:
    assert not FrameHeader.model_fields
    assert not Frame.model_fields
    assert ValueHeader.byte_size() == 4
    assert AckHeader.byte_size() == FrameFooter.byte_size() == 2
    assert ValueFrame.byte_size() == 10
    assert AckFrame.byte_size() == 7
    assert tuple(ValueHeader.model_fields) == (
        "start_code",
        "frame_size",
        "channel_code",
        "command_code",
    )
    assert tuple(AckHeader.model_fields) == ("start_code", "frame_size")
    assert tuple(ValueFrame.model_fields) == ("header", "data", "footer")


def test_round_trip() -> None:
    value = ValueFrame.from_params(_params(), b"\x00\x00\x00\x01")
    assert bytes(value) == GET_POWER_ONE_FRAME
    assert ValueFrame.decode(bytes(value), expected_header=bytes(value.header)) == value
    assert value.header.command_code is CommandCode.GET
    assert value.header.channel_code is ChannelCode.POWER
    assert value.footer.checksum == 0x4D
    assert value.footer.end_code == 0x0D
    ack = AckFrame.from_params(_params(), b"OK!")
    assert bytes(ack) == ACK_OK_FRAME
    assert AckFrame.decode(bytes(ack)).header.start_code is StartCode.RESPONSE
    assert AckFrame.decode(ACK_ERROR_FRAME).data == b"ERR"
    assert bytes(AckFrame.encode_header(_params())) == _ACK_HEADER_RAW


@pytest.mark.parametrize(
    "model,raw",
    [
        (ValueHeader, _VALUE_HEADER_RAW),
        (AckHeader, _ACK_HEADER_RAW),
        (FrameFooter, _VALUE_FOOTER_RAW),
        (ValueFrame, GET_POWER_ONE_FRAME),
        (AckFrame, ACK_OK_FRAME),
    ],
)
def test_binary_models_require_exact_bytes(model: type[TypedBytes], raw: bytes) -> None:
    for invalid in (raw[:-1], raw + b"\x00"):
        with pytest.raises(CniProtocolError, match="size"):
            model.decode(invalid)
    with pytest.raises(TypeError, match="raw must be bytes"):
        model.decode(bytearray(raw))  # type: ignore[arg-type]


def test_decode_data_checks_complete_frame() -> None:
    assert ValueFrame.decode_data(GET_POWER_ONE_FRAME) == b"\x00\x00\x00\x01"
    assert AckFrame.decode_data(ACK_OK_FRAME) == b"OK!"
    with pytest.raises(CniProtocolError, match="checksum"):
        AckFrame.decode_data(ACK_OK_FRAME[:-2] + b"\x00\x0d")


def test_frozen_and_strict_models() -> None:
    header = AckHeader(start_code=StartCode.RESPONSE, frame_size=FrameSize.ACK)
    with pytest.raises(ValidationError):
        header.frame_size = FrameSize.VALUE
    for value in (True, CommandCode.GET, FrameSize.VALUE, 7, 7.0, 256, -1, "7"):
        with pytest.raises(ValidationError):
            AckHeader.model_validate(
                {"start_code": StartCode.RESPONSE, "frame_size": value}
            )
    with pytest.raises(ValidationError):
        AckHeader.model_validate({"start_code": 0x41, "frame_size": FrameSize.ACK})
    with pytest.raises(ValidationError):
        AckHeader.model_validate(
            {"start_code": StartCode.RESPONSE, "frame_size": FrameSize.ACK, "other": 0}
        )
    with pytest.raises(ValidationError):
        AckHeader.from_params(
            {
                "start_code": StartCode.REQUEST,
                "channel_code": CommandCode.SET,  # type: ignore[typeddict-item]
                "command_code": CommandCode.GET,
            }
        )


@pytest.mark.parametrize("position", range(10))
def test_value_frame_rejects_corruption(position: int) -> None:
    raw = bytearray(GET_POWER_ONE_FRAME)
    raw[position] ^= 1
    with pytest.raises(CniProtocolError):
        ValueFrame.decode(bytes(raw))


@pytest.mark.parametrize("position", range(7))
def test_ack_frame_rejects_corruption(position: int) -> None:
    raw = bytearray(ACK_OK_FRAME)
    raw[position] ^= 1
    with pytest.raises(CniProtocolError):
        AckFrame.decode(bytes(raw))


def test_frame_contract() -> None:
    value = ValueFrame.decode(GET_POWER_ONE_FRAME)
    ack = AckFrame.decode(ACK_OK_FRAME)
    with pytest.raises(TypeError, match="header must be ValueHeader"):
        ValueFrame.from_parts(ack.header, bytes(4))
    with pytest.raises(ValidationError, match="data"):
        ValueFrame.from_parts(value.header, b"\x00")
    with pytest.raises(ValidationError):
        ValueFrame(header=value.header, data=value.data, footer=FrameFooter(checksum=0))
    with pytest.raises(CniProtocolError, match="Unexpected frame header"):
        ValueFrame.decode(bytes(value), expected_header=b"\x41\x0a\x00\x00")
    for raw in (bytes(value)[:-1], bytes(value) + b"\x00"):
        with pytest.raises(CniProtocolError):
            ValueFrame.decode(raw)
    with pytest.raises(CniProtocolError):
        ValueFrame.decode(bytes.fromhex("41 0A 02 00 00 00 00 00 4D 0D"))
    with pytest.raises(CniProtocolError):
        AckFrame.decode(ACK_BAD_SIZE_FRAME)


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        bytes.fromhex("53 0A 01"),
        bytes.fromhex("53 09 01 00"),
        bytes.fromhex("01 0A 01 00"),
        bytes.fromhex("53 0A 02 00"),
        bytes.fromhex("53 0A 01 02"),
    ],
)
def test_value_header_rejects_invalid_fields(raw: bytes) -> None:
    with pytest.raises(CniProtocolError):
        ValueHeader.decode(raw)


@pytest.mark.parametrize(
    "raw", [b"", b"\x41", bytes.fromhex("41 08"), bytes.fromhex("01 07")]
)
def test_ack_header_rejects_invalid_fields(raw: bytes) -> None:
    with pytest.raises(CniProtocolError):
        AckHeader.decode(raw)


@pytest.mark.parametrize("raw", [b"", b"\x41\x07", bytes(8)])
def test_ack_frame_rejects_wrong_length(raw: bytes) -> None:
    with pytest.raises(CniProtocolError):
        AckFrame.decode(raw)


@pytest.mark.parametrize("raw", [b"", b"\x00", b"\x00\x0d\x00", b"\x00\x00"])
def test_footer_rejects_invalid_wire_data(raw: bytes) -> None:
    with pytest.raises(CniProtocolError):
        FrameFooter.decode(raw)


@pytest.mark.parametrize(
    "field,value",
    [("start_code", True), ("channel_code", True), ("command_code", True)],
)
def test_params_reject_invalid_enum_fields(field: str, value: object) -> None:
    values: dict[str, object] = dict(_params())
    values[field] = value
    with pytest.raises(ValidationError, match=field):
        ValueHeader.from_params(values)  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match=field):
        AckHeader.from_params(values)  # type: ignore[arg-type]


def test_params_are_dicts_and_reject_extra_fields() -> None:
    params = _params()
    assert isinstance(params, dict)
    values = {**params, "unknown": 1}
    with pytest.raises(ValidationError, match="unknown"):
        AckHeader.from_params(values)  # type: ignore[arg-type]


def test_checksum_valid_invalid_ack_start_is_rejected() -> None:
    with pytest.raises(CniProtocolError):
        AckFrame.decode(bytes.fromhex("01 07 4F 4B 21 C3 0D"))


def test_value_and_ack_header_encoding() -> None:
    value = ValueFrame.encode_header(_params())
    ack = AckFrame.encode_header(_params())
    assert isinstance(value, ValueHeader)
    assert isinstance(ack, AckHeader)
    assert bytes(value) == _VALUE_HEADER_RAW
    assert bytes(ack) == _ACK_HEADER_RAW
    assert ValueFrame.data_size() == 4
    assert AckFrame.data_size() == 3


def test_direct_model_rejects_bad_payload_and_terminator() -> None:
    frame = ValueFrame.decode(GET_POWER_ONE_FRAME)
    with pytest.raises(ValidationError):
        ValueFrame(header=frame.header, data=b"x", footer=frame.footer)
    with pytest.raises(ValidationError):
        FrameFooter.model_validate({"checksum": 0, "end_code": 0})


@pytest.mark.parametrize("width", [3, 4])
def test_fixed_payload_types(width: int) -> None:
    adapter = TypeAdapter(ValueData if width == 4 else AckData)
    assert adapter.validate_python(bytes(width)) == bytes(width)
    for invalid in (bytes(width - 1), bytes(width + 1), "x" * width, bytearray(width)):
        with pytest.raises(ValidationError):
            adapter.validate_python(invalid)


@pytest.mark.parametrize(
    "model,raw",
    [
        (ValueHeader, _VALUE_HEADER_RAW),
        (AckHeader, _ACK_HEADER_RAW),
        (FrameFooter, _VALUE_FOOTER_RAW),
        (ValueFrame, GET_POWER_ONE_FRAME),
        (AckFrame, ACK_OK_FRAME),
        (AckFrame, ACK_ERROR_FRAME),
    ],
)
def test_fixed_width_model_round_trip(model: type[TypedBytes], raw: bytes) -> None:
    decoded = model.decode(raw)
    assert isinstance(decoded, model)
    assert model.byte_size() == len(raw)
    assert bytes(decoded) == raw


@pytest.mark.parametrize("payload", [b"\x00\x01\x02\x03", b"\xff\x80\x00\xff"])
def test_payload_order_is_preserved(payload: bytes) -> None:
    frame = ValueFrame.from_params(_params(), payload)
    assert bytes(frame)[4:8] == payload
    assert ValueFrame.decode(bytes(frame)).data == payload


def test_named_wire_constants() -> None:
    assert ValueHeader.from_params(_params()).frame_size is FrameSize.VALUE
    assert AckHeader.from_params(_params()).frame_size is FrameSize.ACK
    assert ValueFrame.decode(GET_POWER_ONE_FRAME).header.frame_size is FrameSize.VALUE
    assert AckFrame.decode(ACK_OK_FRAME).footer.end_code is EndCode.CR
    with pytest.raises(ValidationError):
        ValueHeader.model_validate({**_params(), "frame_size": FrameSize.ACK})
    for invalid in (True, CommandCode.GET, EndCode.CR, 1.0, "1", -1, 256):
        with pytest.raises(ValidationError):
            FrameFooter.model_validate({"checksum": invalid})


@pytest.mark.parametrize("expected", [b"", b"\x41", b"\x41\x07\x00"])
def test_expected_header_rejects_wrong_length(expected: bytes) -> None:
    with pytest.raises(CniProtocolError, match="Unexpected frame header"):
        AckFrame.decode(ACK_OK_FRAME, expected_header=expected)


@pytest.mark.parametrize("payload", [b"", b"123", b"12345"])
def test_pydantic_rejects_wrong_value_payload_length(payload: bytes) -> None:
    with pytest.raises(ValidationError, match="data"):
        ValueFrame.from_params(_params(), payload)
