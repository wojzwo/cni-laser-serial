"""CNI command definitions and prepared queries."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import cast

from ..core.fields import Field
from ..core.query import PreparedQuery
from ..exceptions import CniCommandRejectedError, CniProtocolError
from .common import CommandCode, StartCode
from .data import ChannelCode
from .frame import AckFrame, Frame, MessageParams, ValueFrame


@dataclass(frozen=True, slots=True)
class GenericCommand:
    """Map request and response directions to their wire frame types."""

    code: CommandCode
    frame_types: Mapping[StartCode, type[Frame]]

    def __post_init__(self) -> None:
        frame_types = dict(self.frame_types)
        if set(frame_types) != set(StartCode):
            raise ValueError("Expected request and response frame types")
        object.__setattr__(self, "frame_types", MappingProxyType(frame_types))

    @property
    def response_size(self) -> int:
        return self.frame_types[StartCode.RESPONSE].byte_size()

    def message_params(
        self, channel_code: ChannelCode, start_code: StartCode
    ) -> MessageParams:
        return MessageParams(
            start_code=start_code,
            channel_code=channel_code,
            command_code=self.code,
        )

    def encode_frame_from_data(
        self, data: bytes, channel_code: ChannelCode, start_code: StartCode
    ) -> bytes:
        frame_type = self.frame_types[start_code]
        params = self.message_params(channel_code, start_code)
        return bytes(frame_type.from_params(params, data))

    def bind_frame_decoder(
        self, channel_code: ChannelCode, start_code: StartCode
    ) -> Callable[[bytes], Frame]:
        frame_type = self.frame_types[start_code]
        params = self.message_params(channel_code, start_code)
        expected_header = bytes(frame_type.encode_header(params))
        expected_size = frame_type.byte_size()

        def decode(raw: bytes) -> Frame:
            if len(raw) != expected_size:
                raise CniProtocolError(
                    f"Unexpected frame size {len(raw)}; expected {expected_size}"
                )
            return frame_type.decode(raw, expected_header=expected_header)

        return decode

    def decode_frame(
        self, frame: bytes, channel_code: ChannelCode, start_code: StartCode
    ) -> Frame:
        """Decode a frame in the specified direction and verify its header."""
        return self.bind_frame_decoder(channel_code, start_code)(frame)


GET = GenericCommand(
    code=CommandCode.GET,
    frame_types={StartCode.REQUEST: ValueFrame, StartCode.RESPONSE: ValueFrame},
)
SET = GenericCommand(
    code=CommandCode.SET,
    frame_types={StartCode.REQUEST: ValueFrame, StartCode.RESPONSE: AckFrame},
)


@dataclass(frozen=True, slots=True)
class TypedCommand[RequestT, ResponseT](ABC):
    """A wire command bound to a canonical field and its response header."""

    command: GenericCommand
    channel_code: ChannelCode
    _decode_frame: Callable[[bytes], Frame] = field(
        init=False, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "_decode_frame",
            self.command.bind_frame_decoder(self.channel_code, StartCode.RESPONSE),
        )

    @abstractmethod
    def encode_request(self, value: RequestT) -> bytes:
        """Encode a complete request frame."""

    @abstractmethod
    def decode_response(self, response: bytes) -> ResponseT:
        """Validate a complete response and interpret the operation result."""

    def prepare_query(self, value: RequestT) -> PreparedQuery[ResponseT]:
        return PreparedQuery(
            request=self.encode_request(value),
            decode_response=self.decode_response,
            response_size=self.command.response_size,
        )


class GetCommand[T](TypedCommand[None, T]):
    """Read one canonical field."""

    __slots__ = ()

    def __init__(self, field: Field[T]) -> None:
        super().__init__(GET, ChannelCode.from_field(field))

    def encode_request(self, value: None = None) -> bytes:
        if value is not None:
            raise TypeError("GET does not accept a request value")
        return self.command.encode_frame_from_data(
            bytes(self.command.frame_types[StartCode.REQUEST].data_size()),
            self.channel_code,
            StartCode.REQUEST,
        )

    def decode_response(self, response: bytes) -> T:
        frame = self._decode_frame(response)
        if not isinstance(frame, ValueFrame):
            raise CniProtocolError("GET requires a value frame")
        # The canonical field identity fixes T; the bound decoder verifies the channel.
        return cast(T, frame.to_value())


class SetCommand[T](TypedCommand[T, None]):
    """Write one canonical field and require a successful acknowledgment."""

    __slots__ = ()

    def __init__(self, field: Field[T]) -> None:
        super().__init__(SET, ChannelCode.from_field(field))

    def encode_request(self, value: T) -> bytes:
        params = self.command.message_params(self.channel_code, StartCode.REQUEST)
        return bytes(ValueFrame.from_value(params, value))

    def decode_response(self, response: bytes) -> None:
        frame = self._decode_frame(response)
        if not isinstance(frame, AckFrame):
            raise CniProtocolError("SET requires an acknowledgment frame")
        ack = frame.to_value()
        if not ack.is_success:
            raise CniCommandRejectedError(
                f"Controller rejected SET for {self.channel_code.name}: {ack.text}"
            )
