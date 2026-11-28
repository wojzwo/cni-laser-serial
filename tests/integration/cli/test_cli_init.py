"""CLI state, preflight initialization, and execution safety checks."""

from __future__ import annotations

import io

import pytest

from cni_laser_serial.cli.main import main
from tests.helpers.fakes import FakeClock, FakeOwnedSerial
from tests.helpers.frames import (
    ACK_ERROR_FRAME,
    ACK_OK_FRAME,
    GET_ENABLED_OFF_FRAME,
    GET_ENABLED_ON_FRAME,
    GET_ENABLED_REQUEST,
    GET_POWER_ONE_FRAME,
    GET_POWER_REQUEST,
    GET_POWER_ZERO_FRAME,
    SET_ENABLED_OFF_REQUEST,
    SET_POWER_ONE_REQUEST,
)


@pytest.mark.parametrize("command", ["state", "init"])
def test_cli_initialization_preview_does_not_open_port(
    command: str,
    owned_port: FakeOwnedSerial,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main([command]) == 0
    assert "Preview only" in capsys.readouterr().out
    assert owned_port.open_calls == 0
    assert owned_port.constructor_calls == []
    assert owned_port.writes == []


def test_cli_state_reads_both_registers_without_writing(
    owned_port: FakeOwnedSerial,
    capsys: pytest.CaptureFixture[str],
) -> None:
    owned_port.responses.extend((GET_ENABLED_ON_FRAME, GET_POWER_ONE_FRAME))
    assert main(["--port", "COM7", "--execute", "state"]) == 0
    assert owned_port.writes == [GET_ENABLED_REQUEST, GET_POWER_REQUEST]
    assert owned_port.open_calls == owned_port.close_calls == 1
    output = capsys.readouterr().out
    assert "Control field: 1" in output
    assert "Power setting: 1" in output


def test_cli_init_probes_before_writing_and_verifies_registers(
    owned_port: FakeOwnedSerial,
    clock: FakeClock,
    capsys: pytest.CaptureFixture[str],
) -> None:
    owned_port.responses.extend(
        (
            GET_ENABLED_ON_FRAME,
            ACK_OK_FRAME,
            ACK_OK_FRAME,
            GET_ENABLED_OFF_FRAME,
            GET_POWER_ONE_FRAME,
        )
    )

    assert main(["--port", "COM7", "--execute", "init"]) == 0
    assert owned_port.writes == [
        GET_ENABLED_REQUEST,
        SET_ENABLED_OFF_REQUEST,
        SET_POWER_ONE_REQUEST,
        GET_ENABLED_REQUEST,
        GET_POWER_REQUEST,
    ]
    assert clock.waits == [pytest.approx(0.5)]
    assert owned_port.open_calls == owned_port.close_calls == 1
    output = capsys.readouterr().out
    assert "Control field: 0" in output
    assert "Power setting: 1" in output
    assert "not independent optical emission feedback" in output


@pytest.mark.parametrize("response", [b"", ACK_OK_FRAME])
def test_cli_init_rejects_invalid_preflight_without_any_set(
    response: bytes,
    owned_port: FakeOwnedSerial,
) -> None:
    owned_port.responses.append(response)
    assert main(["--port", "COM7", "--execute", "init"]) == 1
    assert owned_port.writes == [GET_ENABLED_REQUEST]
    assert owned_port.open_calls == owned_port.close_calls == 1


@pytest.mark.parametrize(
    ("responses", "expected_writes"),
    [
        (
            [GET_ENABLED_ON_FRAME, ACK_ERROR_FRAME],
            [GET_ENABLED_REQUEST, SET_ENABLED_OFF_REQUEST],
        ),
        (
            [GET_ENABLED_ON_FRAME, ACK_OK_FRAME, ACK_ERROR_FRAME],
            [GET_ENABLED_REQUEST, SET_ENABLED_OFF_REQUEST, SET_POWER_ONE_REQUEST],
        ),
    ],
)
def test_cli_init_stops_on_rejected_set(
    responses: list[bytes],
    expected_writes: list[bytes],
    owned_port: FakeOwnedSerial,
) -> None:
    owned_port.responses.extend(responses)
    assert main(["--port", "COM7", "--execute", "init"]) == 1
    assert owned_port.writes == expected_writes
    assert owned_port.open_calls == owned_port.close_calls == 1


def test_cli_on_requires_interactive_confirmation_before_opening_port(
    owned_port: FakeOwnedSerial,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO("y\n"))
    assert main(["--port", "COM7", "--execute", "on"]) == 2
    assert owned_port.open_calls == 0
    assert owned_port.constructor_calls == []
    assert owned_port.writes == []


def test_cli_invalid_power_does_not_open_port(
    owned_port: FakeOwnedSerial,
) -> None:
    assert main(["--port", "COM7", "--execute", "set-power", "0"]) == 2
    assert owned_port.open_calls == 0
    assert owned_port.constructor_calls == []
    assert owned_port.writes == []


def test_cli_state_rejects_zero_power_readback(
    owned_port: FakeOwnedSerial,
) -> None:
    owned_port.responses.extend((GET_ENABLED_ON_FRAME, GET_POWER_ZERO_FRAME))
    assert main(["--port", "COM7", "--execute", "state"]) == 1
    assert owned_port.writes == [GET_ENABLED_REQUEST, GET_POWER_REQUEST]


@pytest.mark.parametrize("command", ["state", "on", "off", "init"])
@pytest.mark.parametrize(
    "options",
    [
        pytest.param([], id="missing-port"),
        pytest.param(["--port", "  "], id="blank-port"),
    ],
)
def test_cli_execute_requires_explicit_port(
    command: str,
    options: list[str],
    owned_port: FakeOwnedSerial,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main([*options, "--execute", command]) == 2
    assert "--port is required" in capsys.readouterr().err
    assert owned_port.open_calls == 0
    assert owned_port.constructor_calls == []
    assert owned_port.writes == []
