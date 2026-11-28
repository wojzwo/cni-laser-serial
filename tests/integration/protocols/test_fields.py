"""Typed field and channel definitions and session integration tests."""

from typing import assert_type

import pytest

from cni_laser_serial.core.fields import Field
from cni_laser_serial.exceptions import CniProtocolError
from cni_laser_serial.protocols.commands import GetCommand
from cni_laser_serial.protocols.session import FLCWSession
from cni_laser_serial.types import (
    EnabledState,
    Fields,
    PowerSetting,
)
from tests.helpers.fakes import FakeSerial
from tests.helpers.frames import (
    ACK_OK_FRAME,
    GET_ENABLED_ON_FRAME,
    GET_POWER_ONE_FRAME,
    GET_POWER_ZERO_FRAME,
    SET_POWER_MAX_REQUEST,
)


def test_noncanonical_field_is_rejected_before_io() -> None:
    fake = FakeSerial(ACK_OK_FRAME)
    client = FLCWSession(connection=fake)
    impostor: Field[int] = Field("power")
    with pytest.raises(ValueError, match="Unknown field"):
        client.get(impostor)
    assert fake.writes == []


def test_session_decodes_domain_values() -> None:
    fake = FakeSerial(GET_ENABLED_ON_FRAME, GET_POWER_ONE_FRAME)
    client = FLCWSession(connection=fake)
    assert client.get(Fields.ENABLED) is EnabledState.ON
    assert client.get(Fields.POWER) == 1
    assert [frame[2] for frame in fake.writes] == [0, 1]


def test_session_encodes_set_before_transmission() -> None:
    fake = FakeSerial(ACK_OK_FRAME)
    client = FLCWSession(connection=fake)
    client.set(Fields.POWER, 100)
    assert fake.writes == [SET_POWER_MAX_REQUEST]


@pytest.mark.parametrize("value", [0, -1, 101, 2**32 - 1])
def test_invalid_power_is_rejected_before_io(value: int) -> None:
    fake = FakeSerial(ACK_OK_FRAME)
    client = FLCWSession(connection=fake)
    with pytest.raises(ValueError):
        client.set(Fields.POWER, value)
    assert fake.writes == []


@pytest.mark.parametrize("value", [True, 0.5, "5", None])
def test_invalid_power_type_is_rejected_before_io(value: object) -> None:
    fake = FakeSerial(ACK_OK_FRAME)
    client = FLCWSession(connection=fake)
    with pytest.raises(ValueError, match="integer"):
        client.set(Fields.POWER, value)  # type: ignore[misc]
    assert fake.writes == []


def test_invalid_wire_power_readback_is_rejected() -> None:
    client = FLCWSession(connection=FakeSerial(GET_POWER_ZERO_FRAME))
    with pytest.raises(CniProtocolError, match="Invalid POWER payload"):
        client.get(Fields.POWER)


def test_prepared_get_preserves_field_result_type() -> None:
    enabled = GetCommand(Fields.ENABLED).prepare_query(None)
    power = GetCommand(Fields.POWER).prepare_query(None)
    assert (
        assert_type(enabled.decode_response(GET_ENABLED_ON_FRAME), EnabledState)
        is EnabledState.ON
    )
    assert assert_type(power.decode_response(GET_POWER_ONE_FRAME), PowerSetting) == 1
    session = FLCWSession(
        connection=FakeSerial(GET_ENABLED_ON_FRAME, GET_POWER_ONE_FRAME)
    )
    assert assert_type(session.get(Fields.ENABLED), EnabledState) is EnabledState.ON
    assert assert_type(session.get(Fields.POWER), PowerSetting) == 1
