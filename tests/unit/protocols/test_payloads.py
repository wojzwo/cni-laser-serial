"""Payload codec round trips and exact wire compatibility."""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest
from pydantic import ValidationError

from cni_laser_serial.core.codec import DataCodec
from cni_laser_serial.core.fields import Field
from cni_laser_serial.exceptions import CniProtocolError
from cni_laser_serial.protocols.data import ACK_CODEC, AckMessage, ChannelCode
from cni_laser_serial.types import (
    ENABLED_STATE_ADAPTER,
    POWER_SETTING_ADAPTER,
    EnabledState,
    Fields,
)


@pytest.mark.parametrize("power", [1, 17, 100])
def test_power_payload_round_trip(power: int) -> None:
    raw = power.to_bytes(4, "big")
    assert ChannelCode.POWER.codec.encode(power) == raw
    assert ChannelCode.POWER.codec.decode(raw) == power


@pytest.mark.parametrize("state", list(EnabledState))
def test_enabled_payload_round_trip(state: EnabledState) -> None:
    raw = state.value.to_bytes(4, "big")
    assert ChannelCode.ENABLED.codec.encode(state) == raw
    assert ChannelCode.ENABLED.codec.decode(raw) is state


@pytest.mark.parametrize("message", list(AckMessage))
def test_ack_payload_round_trip(message: AckMessage) -> None:
    assert len(message.value) == 3
    assert bytes(message) == message.value
    assert ACK_CODEC.encode(message) == message.value
    assert ACK_CODEC.decode(message.value) is message
    assert ACK_CODEC.decode(message) is message
    assert ACK_CODEC.adapter.validate_python(message) is message


def test_all_payloads_use_the_same_codec() -> None:
    assert isinstance(ChannelCode.POWER.codec, DataCodec)
    assert isinstance(ChannelCode.ENABLED.codec, DataCodec)
    assert isinstance(ACK_CODEC, DataCodec)


@pytest.mark.parametrize("channel", [ChannelCode.POWER, ChannelCode.ENABLED])
@pytest.mark.parametrize("raw", [b"", b"\x01", b"\x00\x00\x01", bytes(5)])
def test_register_payloads_reject_wrong_width(channel: ChannelCode, raw: bytes) -> None:
    with pytest.raises(CniProtocolError):
        channel.codec.decode(raw)


@pytest.mark.parametrize("value", [0, 101, 2**32 - 1])
def test_power_rejects_invalid_wire_values(value: int) -> None:
    with pytest.raises(CniProtocolError, match="Invalid POWER payload"):
        ChannelCode.POWER.codec.decode(value.to_bytes(4, "big"))


@pytest.mark.parametrize("value", [2, 256, 2**32 - 1])
def test_enabled_rejects_invalid_wire_values(value: int) -> None:
    with pytest.raises(CniProtocolError, match="Invalid ENABLED payload"):
        ChannelCode.ENABLED.codec.decode(value.to_bytes(4, "big"))


@pytest.mark.parametrize("value", [True, 1.0, "1", EnabledState.ON, None])
def test_power_payload_rejects_noninteger_values(value: object) -> None:
    with pytest.raises(ValidationError):
        ChannelCode.POWER.codec.validate(value)


@pytest.mark.parametrize("value", [True, 1, "1", 1.0, None])
def test_enabled_payload_requires_enum(value: object) -> None:
    with pytest.raises(ValidationError):
        ChannelCode.ENABLED.codec.validate(value)


@pytest.mark.parametrize("raw", [b"", b"OK", b"OK!!", b"BAD", b"OK\x00"])
def test_ack_payload_rejects_unknown_messages(raw: bytes) -> None:
    with pytest.raises(CniProtocolError, match="Invalid ACK payload"):
        ACK_CODEC.decode(raw)


def test_codecs_reject_wrong_domain_type() -> None:
    with pytest.raises(ValidationError):
        ChannelCode.POWER.codec.encode(EnabledState.ON)
    with pytest.raises(ValidationError):
        ChannelCode.ENABLED.codec.encode(True)
    with pytest.raises(ValidationError):
        ACK_CODEC.validate(b"OK!")
    with pytest.raises(ValidationError):
        ACK_CODEC.adapter.validate_python(b"OK!")
    with pytest.raises(TypeError, match="bytes"):
        ACK_CODEC.decode("OK!")  # type: ignore[arg-type]


def test_channel_catalog_is_immutable_and_typed() -> None:
    assert ChannelCode.from_field(Fields.ENABLED) is ChannelCode.ENABLED
    assert ChannelCode.from_field(Fields.POWER) is ChannelCode.POWER
    assert ChannelCode.ENABLED.codec.decode(bytes(4)) is EnabledState.OFF
    assert ChannelCode.POWER.codec.decode(b"\x00\x00\x00\x01") == 1
    with pytest.raises(FrozenInstanceError):
        Fields.POWER.name = "enabled"  # type: ignore[misc]
    assert ChannelCode(0x00) is ChannelCode.ENABLED
    assert ChannelCode(0x01) is ChannelCode.POWER
    assert len(ChannelCode.__members__) == len(ChannelCode)
    with pytest.raises(ValueError):
        ChannelCode(0x02)


def test_field_identity_and_codec_validation_are_canonical() -> None:
    impostor: Field[int] = Field("power")
    assert impostor != Fields.POWER
    assert ChannelCode.POWER.codec.adapter is POWER_SETTING_ADAPTER
    assert ChannelCode.ENABLED.codec.adapter is ENABLED_STATE_ADAPTER
