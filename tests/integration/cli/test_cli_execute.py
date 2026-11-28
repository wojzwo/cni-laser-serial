"""CLI execution and error codes with an injected fake serial implementation."""

from __future__ import annotations

import pytest

from cni_laser_serial.cli.main import main
from tests.helpers.fakes import FakeOwnedSerial
from tests.helpers.frames import (
    ACK_ERROR_FRAME,
    ACK_OK_FRAME,
    GET_ENABLED_ON_FRAME,
    GET_POWER_ONE_FRAME,
    SET_ENABLED_OFF_REQUEST,
)


@pytest.mark.parametrize(
    ("response", "expected_status"),
    [(ACK_OK_FRAME, 0), (ACK_ERROR_FRAME, 1)],
)
def test_cli_execute_off_reports_controller_ack(
    response: bytes,
    expected_status: int,
    owned_port: FakeOwnedSerial,
) -> None:
    owned_port.responses.append(response)
    assert main(["--port", "COM7", "--execute", "off"]) == expected_status
    assert owned_port.writes == [SET_ENABLED_OFF_REQUEST]
    assert owned_port.open_calls == 1
    assert owned_port.close_calls == 1


@pytest.mark.parametrize(
    ("action", "power", "response"),
    [
        ("enabled", None, GET_ENABLED_ON_FRAME),
        ("power", None, GET_POWER_ONE_FRAME),
        ("set-power", 50, ACK_OK_FRAME),
        ("on", None, ACK_OK_FRAME),
        ("off", None, ACK_OK_FRAME),
    ],
)
def test_cli_primitive_execution_matches_preview(
    action: str,
    power: int | None,
    response: bytes,
    owned_port: FakeOwnedSerial,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    owned_port.responses.append(response)
    monkeypatch.setattr("cni_laser_serial.cli.main._confirm_on", lambda: True)
    argv = [action]
    if power is not None:
        argv.append(str(power))
    assert main(argv) == 0
    preview = capsys.readouterr().out
    assert owned_port.writes == []
    assert owned_port.open_calls == 0
    assert owned_port.constructor_calls == []
    assert main(["--port", "COM7", "--execute", *argv]) == 0
    assert len(owned_port.writes) == 1
    assert f"TX (preview 1/1): {owned_port.writes[0].hex(' ').upper()}" in preview
    assert owned_port.open_calls == owned_port.close_calls == 1
    assert owned_port.port == "COM7"
