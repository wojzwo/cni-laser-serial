"""Offline CLI previews use the declared typed register catalog."""

import pytest

from cni_laser_serial.cli.main import main
from tests.helpers.fakes import FakeOwnedSerial
from tests.helpers.frames import (
    GET_ENABLED_REQUEST,
    GET_POWER_REQUEST,
    SET_ENABLED_OFF_REQUEST,
    SET_ENABLED_ON_REQUEST,
    SET_POWER_MAX_REQUEST,
)


def test_cli_uses_distribution_name(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--help"]) == 0
    assert "usage: cni-laser-serial " in capsys.readouterr().out
    assert main(["--version"]) == 0
    assert capsys.readouterr().out.startswith("cni-laser-serial ")


@pytest.mark.parametrize(
    ("action", "frame"),
    [
        ("enabled", GET_ENABLED_REQUEST),
        ("power", GET_POWER_REQUEST),
        ("on", SET_ENABLED_ON_REQUEST),
        ("off", SET_ENABLED_OFF_REQUEST),
    ],
)
def test_preview_uses_expected_frames(
    action: str,
    frame: bytes,
    owned_port: FakeOwnedSerial,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main([action]) == 0
    assert f"TX (preview 1/1): {frame.hex(' ').upper()}" in capsys.readouterr().out
    assert owned_port.constructor_calls == []


def test_set_power_preview_encodes_valid_setting(
    owned_port: FakeOwnedSerial,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["set-power", "100"]) == 0
    assert f"TX (preview 1/1): {SET_POWER_MAX_REQUEST.hex(' ').upper()}" in (
        capsys.readouterr().out
    )
    assert owned_port.constructor_calls == []


@pytest.mark.parametrize("value", [0, -1, 101])
def test_set_power_preview_rejects_invalid_settings(
    value: int, owned_port: FakeOwnedSerial
) -> None:
    assert main(["set-power", str(value)]) == 2
    assert owned_port.constructor_calls == []
