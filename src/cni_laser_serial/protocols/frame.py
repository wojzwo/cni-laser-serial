"""Declarative CNI frames using Pydantic and PDC Struct."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, Final, Self, TypedDict

from pydantic import (
    ConfigDict,
    TypeAdapter,
    field_validator,
    model_validator,
    with_config,
)

from ..core.binary import TypedBytes, UInt8, UInt8Field
from ..exceptions import CniProtocolError
from .common import (
    AckData,
    CommandCode,
    EndCode,
    FrameSize,
    StartCode,
    ValueData,
    checksum,
)
from .data import ACK_CODEC, AckMessage, ChannelCode, FieldValue


@with_config(ConfigDict(strict=True, extra="forbid"))
class MessageParams(TypedDict):
    start_code: StartCode
    channel_code: ChannelCode
    command_code: CommandCode


_MESSAGE_PARAMS_ADAPTER: TypeAdapter[MessageParams] = TypeAdapter(MessageParams)


class FrameHeader(TypedBytes):
    """Common header behavior; concrete headers declare their own fields."""

    expected_size: ClassVar[FrameSize]

    if TYPE_CHECKING:
        frame_size: FrameSize

    @classmethod
    def from_params(cls, params: MessageParams) -> Self:
        validated = _MESSAGE_PARAMS_ADAPTER.validate_python(params)
        return cls.model_validate(
            {
                name: value
                for name, value in validated.items()
                if name in cls.model_fields
            }
        )

    @field_validator("frame_size", check_fields=False)
    @classmethod
    def _validate_frame_size(cls, value: FrameSize) -> FrameSize:
        if value is not cls.expected_size:
            raise ValueError(f"Expected frame size {int(cls.expected_size)}")
        return value


class ValueHeader(FrameHeader):
    expected_size = FrameSize.VALUE

    start_code: UInt8Field[StartCode]
    frame_size: UInt8Field[FrameSize] = FrameSize.VALUE
    channel_code: UInt8Field[ChannelCode]
    command_code: UInt8Field[CommandCode]


class AckHeader(FrameHeader):
    expected_size = FrameSize.ACK

    start_code: UInt8Field[StartCode]
    frame_size: UInt8Field[FrameSize] = FrameSize.ACK


class FrameFooter(TypedBytes):
    checksum: UInt8
    end_code: UInt8Field[EndCode] = EndCode.CR


class Frame(TypedBytes):
    """Common CNI framing behavior without inherited binary fields."""

    if TYPE_CHECKING:
        header: FrameHeader
        data: bytes
        footer: FrameFooter

    @classmethod
    def header_type(cls) -> type[FrameHeader]:
        annotation = cls.model_fields["header"].annotation
        if not isinstance(annotation, type) or not issubclass(annotation, FrameHeader):
            raise TypeError("Expected a concrete FrameHeader")
        return annotation

    @classmethod
    def data_size(cls) -> int:
        return cls.byte_size() - cls.header_type().byte_size() - FrameFooter.byte_size()

    @classmethod
    def encode_header(cls, params: MessageParams) -> FrameHeader:
        return cls.header_type().from_params(params)

    @classmethod
    def from_params(cls, params: MessageParams, data: bytes) -> Self:
        return cls.from_parts(cls.encode_header(params), data)

    @classmethod
    def from_parts(cls, header: FrameHeader, data: bytes) -> Self:
        header_type = cls.header_type()
        if not isinstance(header, header_type):
            raise TypeError(f"header must be {header_type.__name__}")
        if not isinstance(data, bytes):
            raise TypeError("data must be bytes")
        footer = FrameFooter(checksum=checksum(bytes(header) + data))
        return cls.model_validate({"header": header, "data": data, "footer": footer})

    @model_validator(mode="after")
    def _validate_frame(self) -> Self:
        if self.header.frame_size != self.byte_size():
            raise ValueError("Invalid frame size field")
        if self.footer.checksum != checksum(bytes(self.header) + self.data):
            raise ValueError("Invalid frame checksum")
        return self

    @classmethod
    def decode(cls, raw: bytes, *, expected_header: bytes | None = None) -> Self:
        frame = super().decode(raw)
        if expected_header is not None and bytes(frame.header) != expected_header:
            raise CniProtocolError("Unexpected frame header")
        return frame

    @classmethod
    def decode_data(cls, raw: bytes, *, expected_header: bytes | None = None) -> bytes:
        """Validate the complete frame and return its payload."""
        return cls.decode(raw, expected_header=expected_header).data


class ValueFrame(Frame):
    header: ValueHeader
    data: ValueData
    footer: FrameFooter

    @classmethod
    def from_value(cls, params: MessageParams, value: object) -> Self:
        header = ValueHeader.from_params(params)
        codec = header.channel_code.codec
        return cls.from_parts(header, codec.encode(value))

    def to_value(self) -> FieldValue:
        codec = self.header.channel_code.codec
        return codec.decode(self.data)


class AckFrame(Frame):
    header: AckHeader
    data: AckData
    footer: FrameFooter

    @classmethod
    def from_value(cls, params: MessageParams, value: AckMessage) -> Self:
        return cls.from_params(params, ACK_CODEC.encode(value))

    def to_value(self) -> AckMessage:
        return ACK_CODEC.decode(self.data)


VALUE_FRAME_HEADER_SIZE: Final = ValueHeader.byte_size()
ACK_FRAME_HEADER_SIZE: Final = AckHeader.byte_size()
VALUE_FRAME_SIZE: Final = ValueFrame.byte_size()
ACK_FRAME_SIZE: Final = AckFrame.byte_size()

if VALUE_FRAME_SIZE != FrameSize.VALUE or ACK_FRAME_SIZE != FrameSize.ACK:
    raise RuntimeError("CNI frame layout does not match its declared wire size")
