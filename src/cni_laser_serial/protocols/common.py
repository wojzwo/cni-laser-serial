"""CNI identifiers and declarative binary models."""

from __future__ import annotations

from enum import IntEnum
from typing import Annotated, Final

from pydantic import Field


class StartCode(IntEnum):
    REQUEST = 0x53
    RESPONSE = 0x41


class CommandCode(IntEnum):
    GET = 0x00
    SET = 0x01


class FrameSize(IntEnum):
    VALUE = 0x0A
    ACK = 0x07


class EndCode(IntEnum):
    CR = 0x0D


FRAME_SIZE_INDEX: Final = 1
VALUE_FRAME_DATA_SIZE: Final = 4
ACK_FRAME_DATA_SIZE: Final = 3
CHECKSUM_MASK: Final = 0xFF


def describe_partial_response(raw: bytes, expected_size: int) -> str:
    """Describe an incomplete read without accepting or resynchronizing a frame."""
    if len(raw) <= FRAME_SIZE_INDEX:
        return "Frame size byte unavailable"
    if raw[0] != StartCode.RESPONSE:
        return f"Unexpected response start 0x{raw[0]:02X}; frame size not trusted"

    declared = raw[FRAME_SIZE_INDEX]
    if declared not in (FrameSize.ACK, FrameSize.VALUE):
        return f"Invalid declared frame size {declared}"

    if declared == expected_size:
        relation = "matches expected size"
    elif declared < expected_size:
        relation = f"smaller than expected {expected_size}"
    else:
        relation = f"larger than expected {expected_size}"

    received = len(raw)
    if received < declared:
        detail = f"incomplete declared frame ({declared - received} bytes missing)"
    elif received == declared:
        detail = "declared byte count received; frame not validated"
    else:
        detail = f"{received - declared} bytes beyond declared size"
    return f"Declared frame size {declared} ({relation}); {detail}"


def checksum(data: bytes) -> int:
    """Calculate the byte sum modulo 256 (not a CRC)."""
    return sum(data) & CHECKSUM_MASK


ValueData = Annotated[
    bytes,
    Field(
        strict=True, min_length=VALUE_FRAME_DATA_SIZE, max_length=VALUE_FRAME_DATA_SIZE
    ),
]
AckData = Annotated[
    bytes,
    Field(strict=True, min_length=ACK_FRAME_DATA_SIZE, max_length=ACK_FRAME_DATA_SIZE),
]
