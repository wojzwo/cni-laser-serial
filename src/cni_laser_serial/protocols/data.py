"""Typed payload codecs and CNI channel definitions."""

from __future__ import annotations

from collections.abc import Mapping
from enum import Enum, IntEnum, unique
from struct import Struct
from types import MappingProxyType
from typing import Final, cast

from pydantic import ConfigDict, TypeAdapter

from ..core.codec import DataCodec
from ..core.fields import Field
from ..types import (
    ENABLED_STATE_ADAPTER,
    POWER_SETTING_ADAPTER,
    EnabledState,
    Fields,
    PowerSetting,
)
from .common import (
    ACK_FRAME_DATA_SIZE,
    VALUE_FRAME_DATA_SIZE,
)

_UINT32 = Struct(">I")


def _unpack_uint32(raw: bytes) -> int:
    return cast(int, _UINT32.unpack(raw)[0])


class AckMessage(bytes, Enum):
    """Three-byte ASCII acknowledgment messages."""

    OK = b"OK!"
    ERROR = b"ERR"

    @property
    def text(self) -> str:
        return self.value.decode("ascii")

    @property
    def is_success(self) -> bool:
        return self is AckMessage.OK


ACK_CODEC: DataCodec[AckMessage] = DataCodec(
    name="ACK",
    adapter=TypeAdapter(AckMessage, config=ConfigDict(strict=True)),
    pack=bytes,
    unpack=AckMessage,
)

if _UINT32.size != VALUE_FRAME_DATA_SIZE or any(
    len(message.value) != ACK_FRAME_DATA_SIZE for message in AckMessage
):
    raise RuntimeError("CNI payload layout does not match its wire size")


FieldValue = PowerSetting | EnabledState


@unique
class ChannelCode(IntEnum):
    """Numeric wire channel identifiers."""

    ENABLED = 0x00
    POWER = 0x01

    @property
    def codec(self) -> DataCodec[PowerSetting] | DataCodec[EnabledState]:
        return _CHANNELS[self][1]

    @classmethod
    def from_field[T](cls, field: Field[T]) -> ChannelCode:
        """Resolve a canonical domain field to its wire channel code."""
        for code, (identity, _) in _CHANNELS.items():
            if identity is field:
                return code
        raise ValueError(f"Unknown field: {field!r}")


_CHANNELS: Final[
    Mapping[
        ChannelCode,
        tuple[
            Field[PowerSetting] | Field[EnabledState],
            DataCodec[PowerSetting] | DataCodec[EnabledState],
        ],
    ]
] = MappingProxyType(
    {
        ChannelCode.ENABLED: (
            Fields.ENABLED,
            DataCodec[EnabledState](
                name="ENABLED",
                adapter=ENABLED_STATE_ADAPTER,
                pack=lambda value: _UINT32.pack(value.to_int()),
                unpack=lambda raw: EnabledState.from_int(_unpack_uint32(raw)),
            ),
        ),
        ChannelCode.POWER: (
            Fields.POWER,
            DataCodec[PowerSetting](
                name="POWER",
                adapter=POWER_SETTING_ADAPTER,
                pack=_UINT32.pack,
                unpack=_unpack_uint32,
            ),
        ),
    }
)
