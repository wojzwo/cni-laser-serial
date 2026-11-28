"""Offline integration against actual pySerial and a Linux kernel byte stream."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Iterator

import pytest

from cni_laser_serial import CniProtocolError, CniTimeoutError, EnabledState, FLCWLaser
from cni_laser_serial.protocols.session import FLCWSession
from tests.helpers.frames import (
    ACK_OK_FRAME,
    GET_ENABLED_ON_FRAME,
    GET_ENABLED_REQUEST,
    GET_POWER_ONE_FRAME,
    GET_POWER_REQUEST,
    SET_ENABLED_OFF_REQUEST,
)
from tests.helpers.pty_controller import Exchange, PtyController, open_pty_controller


@pytest.fixture
def controller() -> Iterator[PtyController]:
    if not sys.platform.startswith("linux"):
        pytest.skip("Linux PTY integration requires a Linux kernel")
    with open_pty_controller() as emulator:
        yield emulator


def test_owned_serial_session_reads_from_pty(controller: PtyController) -> None:
    with FLCWSession(controller.port, timeout=1.0) as session:
        laser = FLCWLaser(session)
        with controller.serve(Exchange(GET_ENABLED_REQUEST, (GET_ENABLED_ON_FRAME,))):
            assert laser.get_enabled() is EnabledState.ON
            assert laser.info.port == controller.port


@pytest.mark.parametrize("split", [1, 2, 4, 9])
def test_fragmented_value_frame(controller: PtyController, split: int) -> None:
    chunks = (GET_POWER_ONE_FRAME[:split], GET_POWER_ONE_FRAME[split:])
    with (
        FLCWSession(controller.port, timeout=1.0) as session,
        controller.serve(Exchange(GET_POWER_REQUEST, chunks)),
    ):
        assert FLCWLaser(session).get_power() == 1


def test_fragmented_ack_and_subsequent_read(controller: PtyController) -> None:
    with FLCWSession(controller.port, timeout=1.0) as session:
        laser = FLCWLaser(session)
        with controller.serve(
            Exchange(
                SET_ENABLED_OFF_REQUEST,
                (ACK_OK_FRAME[:2], ACK_OK_FRAME[2:5], ACK_OK_FRAME[5:]),
            ),
            Exchange(GET_POWER_REQUEST, (GET_POWER_ONE_FRAME,)),
        ):
            laser.disable()
            assert laser.get_power() == 1


@pytest.mark.parametrize("partial", [b"", b"\x41", GET_POWER_ONE_FRAME[:4]])
def test_partial_response_survives_real_serial_timeout(
    controller: PtyController, partial: bytes
) -> None:
    with FLCWSession(controller.port, timeout=0.5) as session:
        laser = FLCWLaser(session)
        with controller.serve(
            Exchange(GET_POWER_REQUEST, (GET_POWER_ONE_FRAME,)),
            Exchange(GET_POWER_REQUEST, (partial,) if partial else ()),
            Exchange(GET_POWER_REQUEST, (GET_POWER_ONE_FRAME,)),
        ):
            assert laser.get_power() == 1
            with pytest.raises(CniTimeoutError) as caught:
                laser.get_power()
            assert caught.value.partial_response == partial
            assert caught.value.expected_size == 10
            assert laser.get_power() == 1


def test_invalid_checksum_on_real_byte_stream(controller: PtyController) -> None:
    invalid = GET_POWER_ONE_FRAME[:-2] + b"\x00\x0d"
    with (
        FLCWSession(controller.port, timeout=1.0) as session,
        controller.serve(Exchange(GET_POWER_REQUEST, (invalid,))),
        pytest.raises(CniProtocolError, match="checksum"),
    ):
        FLCWLaser(session).get_power()


def test_stale_input_is_discarded_before_request(controller: PtyController) -> None:
    with FLCWSession(controller.port, timeout=1.0) as session:
        controller.send(ACK_OK_FRAME)
        controller.wait_for_buffered_input()
        with controller.serve(Exchange(GET_POWER_REQUEST, (GET_POWER_ONE_FRAME,))):
            assert FLCWLaser(session).get_power() == 1


def test_delayed_ack_after_next_request_is_not_a_value_frame(
    controller: PtyController,
) -> None:
    with FLCWSession(controller.port, timeout=0.5) as session:
        laser = FLCWLaser(session)
        with controller.serve(
            Exchange(SET_ENABLED_OFF_REQUEST, ()),
            # Model an old ACK arriving after the new request and input reset.
            Exchange(GET_POWER_REQUEST, (ACK_OK_FRAME,)),
        ):
            with pytest.raises(CniTimeoutError):
                laser.disable()
            with pytest.raises(CniTimeoutError, match="declared byte count received"):
                laser.get_power()


def test_exclusive_owned_pty_rejects_second_exclusive_owner(
    controller: PtyController,
) -> None:
    from cni_laser_serial import CniTransportError
    from cni_laser_serial.transports import SerialTransport

    with (
        SerialTransport(controller.port, timeout=1.0, baudrate=115200, exclusive=True),
        pytest.raises(CniTransportError),
        SerialTransport(controller.port, timeout=1.0, baudrate=115200, exclusive=True),
    ):
        pass


def test_default_exclusive_conflicts_across_processes(
    controller: PtyController,
) -> None:
    from cni_laser_serial.transports import SerialTransport

    child = (
        "import sys\n"
        "from cni_laser_serial import CniTransportError\n"
        "from cni_laser_serial.transports import SerialTransport\n"
        "try:\n"
        "    with SerialTransport(sys.argv[1], timeout=1.0, baudrate=115200):\n"
        "        pass\n"
        "except CniTransportError:\n"
        "    sys.exit(42)\n"
    )
    with SerialTransport(controller.port, timeout=1.0, baudrate=115200):
        blocked = subprocess.run(
            [sys.executable, "-c", child, controller.port],
            capture_output=True,
            timeout=10,
            check=False,
        )
        assert blocked.returncode == 42, blocked.stderr.decode()
    reopened = subprocess.run(
        [sys.executable, "-c", child, controller.port],
        capture_output=True,
        timeout=10,
        check=False,
    )
    assert reopened.returncode == 0, reopened.stderr.decode()


def test_exclusive_can_be_disabled_explicitly(controller: PtyController) -> None:
    from cni_laser_serial.transports import SerialTransport

    # POSIX flock is advisory: an explicitly noncooperating opener is not blocked.
    with (
        SerialTransport(controller.port, timeout=1.0, baudrate=115200),
        SerialTransport(controller.port, timeout=1.0, baudrate=115200, exclusive=False),
    ):
        pass
