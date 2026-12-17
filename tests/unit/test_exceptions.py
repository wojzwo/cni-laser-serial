"""Classify wire-level errors without changing preflight input validation."""

from __future__ import annotations

import pytest

from cni_laser_serial import (
    CniLaserError,
    CniProtocolError,
    CniTimeoutError,
    CniTransportError,
)
from cni_laser_serial.protocols.commands import GET
from cni_laser_serial.protocols.common import StartCode
from cni_laser_serial.protocols.data import ChannelCode
from cni_laser_serial.transports.serial import SerialTransport
from tests.helpers.fakes import FakeSerial
from tests.helpers.frames import GET_ENABLED_BAD_CHECKSUM_FRAME


def test_corrupt_response_raises_typed_protocol_error() -> None:
    with pytest.raises(CniProtocolError, match="checksum") as error:
        GET.decode_frame(
            GET_ENABLED_BAD_CHECKSUM_FRAME,
            ChannelCode.ENABLED,
            StartCode.RESPONSE,
        )
    assert isinstance(error.value, ValueError)
    assert isinstance(error.value, CniLaserError)


def test_missing_response_raises_typed_timeout() -> None:
    with pytest.raises(CniTimeoutError, match="Expected 10 response bytes") as error:
        SerialTransport(connection=FakeSerial()).query(b"request", 10)
    assert isinstance(error.value, TimeoutError)
    assert isinstance(error.value, CniLaserError)


def test_partial_write_raises_typed_transport_error() -> None:
    with pytest.raises(CniTransportError, match="Partial serial write") as error:
        SerialTransport(connection=FakeSerial(written=1)).write(b"request")
    assert isinstance(error.value, OSError)
    assert isinstance(error.value, CniLaserError)


def test_bad_request_is_still_local_value_error() -> None:
    with pytest.raises(ValueError) as error:
        GET.encode_frame_from_data(b"bad", ChannelCode.ENABLED, StartCode.REQUEST)
    assert not isinstance(error.value, CniLaserError)
