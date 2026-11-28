"""Device construction, ownership, and effective endpoint metadata."""

from __future__ import annotations

import pytest

from cni_laser_serial import (
    FLCWLaser,
    LaserSpec,
    open_device,
)
from cni_laser_serial.devices.flcw import HARDWARE_VERIFIED_MODELS
from cni_laser_serial.protocols.session import FLCWSession
from tests.helpers.fakes import FakeOwnedSerial, FakeSerial


def test_open_device_closes_its_own_port(owned_port: FakeOwnedSerial) -> None:
    with open_device("COM7", model="FL-1064-CW-20W") as laser:
        assert isinstance(laser, FLCWLaser)
        assert laser.info.spec == HARDWARE_VERIFIED_MODELS["FL-1064-CW-20W"]
        assert laser.info.port == "COM7"
        assert len(owned_port.constructor_calls) == 1
        options = owned_port.constructor_calls[0]
        assert options["baudrate"] == 115200
        assert options["timeout"] == options["write_timeout"] == 2.0
        assert owned_port.open_calls == 1
        assert owned_port.close_calls == 0
        assert owned_port.writes == []
    assert owned_port.close_calls == 1


def test_open_device_requires_port_without_borrowed_connection(
    owned_port: FakeOwnedSerial,
) -> None:
    with pytest.raises(ValueError, match="explicit serial port"), open_device():
        pass
    assert owned_port.constructor_calls == []


def test_open_device_does_not_manage_injected_connection() -> None:
    connection = FakeSerial()
    with open_device(connection=connection) as laser:
        assert isinstance(laser, FLCWLaser)
        assert laser.info.spec == LaserSpec()
        assert laser.info.port is None
    assert connection.writes == []


def test_injected_connection_rejects_owned_port_configuration() -> None:
    with (
        pytest.raises(ValueError, match="cannot be combined with connection"),
        open_device(port="COM12", connection=FakeSerial()),
    ):
        pass


def test_owned_endpoint_is_normalized(owned_port: FakeOwnedSerial) -> None:
    with open_device(port="  COM7  ") as laser:
        assert laser.info.port == owned_port.port == "COM7"


def test_invalid_metadata_is_rejected_before_port_creation(
    owned_port: FakeOwnedSerial,
) -> None:
    with pytest.raises(ValueError, match="model"), open_device("COM7", model=" "):
        pass
    assert owned_port.constructor_calls == []


def test_direct_device_preserves_caller_owned_session_and_explicit_fields() -> None:
    session = FLCWSession(connection=FakeSerial())
    spec = LaserSpec(
        model="FL-1064-CW-20W",
        wavelength_nm=1065,
        rated_output_power_w=19.5,
    )
    laser = FLCWLaser(session, spec)
    assert laser.info.spec == spec


def test_both_factory_paths_resolve_same_model() -> None:
    spec = LaserSpec(model="FL-1064-CW-20W")
    created = FLCWLaser(FLCWSession(connection=FakeSerial()), spec)
    with open_device(model=spec.model, connection=FakeSerial()) as opened:
        assert (
            created.info.spec
            == opened.info.spec
            == HARDWARE_VERIFIED_MODELS["FL-1064-CW-20W"]
        )


def test_direct_device_does_not_perform_serial_io() -> None:
    fake = FakeSerial()
    device = FLCWLaser(FLCWSession(connection=fake), LaserSpec())
    assert device.info.spec.model == "FL-XXXX-CW"
    assert fake.writes == []


def test_direct_device_rejects_non_spec() -> None:
    with pytest.raises(TypeError, match="LaserSpec"):
        FLCWLaser(FLCWSession(connection=FakeSerial()), "model")  # type: ignore[arg-type]


def test_direct_laser_resolves_default_and_named_specifications() -> None:
    session = FLCWSession(connection=FakeSerial())
    assert FLCWLaser(session).info.spec == LaserSpec()
    laser = FLCWLaser(session, LaserSpec(model="FL-1064-CW-20W"))
    assert laser.info.spec == HARDWARE_VERIFIED_MODELS["FL-1064-CW-20W"]
    assert laser.info.port is None


def test_factory_accepts_typed_model_without_transmission() -> None:
    from cni_laser_serial import FL_1064_CW_20W, FL_XXXX_CW

    fake = FakeSerial()
    with open_device(model=FL_1064_CW_20W, connection=fake) as laser:
        assert laser.info.spec == FL_1064_CW_20W
        assert laser.info.matches_verified_model
    with open_device(model=FL_XXXX_CW, connection=fake) as laser:
        assert not laser.info.matches_verified_model
    assert fake.writes == []


@pytest.mark.parametrize(
    ("model", "wavelength", "power"),
    [
        ("FL-488-CW-250mW", 488, 0.25),
        ("FL-1080-CW", 1080, None),
        ("FL-1080-CW-unknown", 1080, None),
        ("custom-controller", None, None),
    ],
)
def test_factory_resolves_recognized_model_fragments_without_io(
    model: str, wavelength: int | None, power: float | None
) -> None:
    fake = FakeSerial()
    with open_device(model=model, connection=fake) as laser:
        assert laser.info.spec.model == model
        assert laser.info.spec.wavelength_nm == wavelength
        assert laser.info.spec.rated_output_power_w == power
    assert fake.writes == []


def test_open_device_owns_only_its_created_session(owned_port: FakeOwnedSerial) -> None:
    with open_device("COM7") as laser:
        assert laser.info.spec.model == "FL-XXXX-CW"
        assert owned_port.open_calls == 1
        assert owned_port.close_calls == 0

    assert owned_port.close_calls == 1


def test_injected_session_is_not_opened_or_closed_by_device(
    owned_port: FakeOwnedSerial,
) -> None:
    with FLCWSession("COM7", timeout=1.0) as shared:
        assert owned_port.open_calls == 1
        laser = FLCWLaser(shared, LaserSpec())
        assert laser.info.spec.model == "FL-XXXX-CW"
        assert owned_port.open_calls == 1
        assert owned_port.close_calls == 0

    assert owned_port.close_calls == 1


def test_device_constructor_accepts_only_ready_dependencies() -> None:
    session = FLCWSession(connection=FakeSerial())
    spec = LaserSpec()
    assert FLCWLaser(session, spec).info.spec == spec
    with pytest.raises(TypeError):
        FLCWLaser(port="/dev/ttyUSB1")  # type: ignore[call-arg]
