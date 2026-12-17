"""Offline checks for the raw byte transport layer."""

from __future__ import annotations

import pytest
import serial
from pydantic import ValidationError

from cni_laser_serial.exceptions import CniTimeoutError, CniTransportError
from cni_laser_serial.transports.serial import SerialTransport
from tests.helpers.fakes import FakeOwnedSerial, FakeSerial
from tests.helpers.frames import ACK_OK_FRAME, SET_ENABLED_ON_REQUEST


def test_transport_exchanges_raw_bytes() -> None:
    reply = ACK_OK_FRAME
    request = SET_ENABLED_ON_REQUEST
    fake = FakeSerial(reply)

    with SerialTransport(connection=fake) as transport:
        assert transport.query(request, len(reply)) == reply

    assert fake.writes == [request]
    assert fake.reset_calls == 1
    assert fake.flush_calls == 1


def test_transport_rejects_partial_write() -> None:
    fake = FakeSerial(b"", written=2)
    with pytest.raises(OSError, match="Partial serial write"):
        SerialTransport(connection=fake).query(b"1234", 7)


def test_transport_rejects_missing_write_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = FakeSerial(b"reply")

    def write_without_count(data: bytes) -> None:
        fake.writes.append(data)

    monkeypatch.setattr(fake, "write", write_without_count)
    with pytest.raises(CniTransportError, match="Serial write returned no byte count"):
        SerialTransport(connection=fake).query(b"request", 5)

    assert fake.writes == [b"request"]
    assert fake.flush_calls == 0
    assert fake.responses == [b"reply"]


def test_transport_rejects_incomplete_read() -> None:
    fake = FakeSerial(b"\x41\x07")
    with pytest.raises(
        CniTimeoutError, match="Expected 7 response bytes, received 2"
    ) as error:
        SerialTransport(connection=fake).query(b"request", 7)
    assert error.value.partial_response == b"\x41\x07"
    assert error.value.expected_size == 7


def test_transport_write_and_read_are_independent() -> None:
    fake = FakeSerial(b"reply")
    transport = SerialTransport(connection=fake)

    transport.write(b"request")
    assert transport.read(5) == b"reply"
    assert fake.writes == [b"request"]
    assert fake.flush_calls == 1
    assert fake.reset_calls == 0


@pytest.mark.parametrize("size", [0, -1, True, 2.5])
def test_transport_read_rejects_invalid_size(size: int) -> None:
    fake = FakeSerial(b"reply")
    transport = SerialTransport(connection=fake)

    with pytest.raises(ValidationError):
        transport.read(size)

    assert fake.responses == [b"reply"]


@pytest.mark.parametrize("size", [0, -1, True, 2.5])
def test_transport_query_rejects_invalid_size_before_write(size: int) -> None:
    fake = FakeSerial(b"reply")
    transport = SerialTransport(connection=fake)

    with pytest.raises(ValidationError):
        transport.query(b"request", size)

    assert fake.writes == []
    assert fake.reset_calls == 0


@pytest.mark.parametrize(
    ("port", "timeout", "baudrate", "exclusive"),
    [
        ("COM12", None, None, None),
        (None, 0.5, None, None),
        (None, None, 115200, None),
        (None, None, None, False),
        ("", float("nan"), None, None),
    ],
)
def test_transport_injected_connection_rejects_owned_port_configuration(
    port: str | None,
    timeout: float | None,
    baudrate: int | None,
    exclusive: bool | None,
) -> None:
    fake = FakeSerial(b"reply")
    with pytest.raises(ValueError, match="cannot be combined with connection"):
        SerialTransport(
            port=port,
            timeout=timeout,
            baudrate=baudrate,
            exclusive=exclusive,
            connection=fake,
        )
    assert fake.writes == []
    assert fake.reset_calls == 0


@pytest.mark.parametrize(
    ("port", "timeout"),
    [
        ("", 2.0),
        ("  ", 2.0),
        ("/dev/ttyUSB0", 0.0),
        ("/dev/ttyUSB0", -1.0),
        ("/dev/ttyUSB0", float("nan")),
        ("/dev/ttyUSB0", float("inf")),
        ("/dev/ttyUSB0", True),
    ],
)
def test_transport_validates_owned_port_configuration(
    port: str, timeout: float
) -> None:
    with pytest.raises(ValueError):
        SerialTransport(port=port, timeout=timeout, baudrate=9600)


def test_transport_opens_and_closes_only_owned_connection(
    owned_port: FakeOwnedSerial,
) -> None:
    with SerialTransport(port=" /dev/ttyS0 ", timeout=1.5, baudrate=9600):
        assert owned_port.port == "/dev/ttyS0"
        assert owned_port.dtr is False
        assert owned_port.rts is False
        assert owned_port.open_calls == 1
        assert owned_port.close_calls == 0

    assert owned_port.close_calls == 1


@pytest.mark.parametrize(
    ("port", "timeout", "baudrate"),
    [(None, 1.0, 9600), ("COM7", None, 9600), ("COM7", 1.0, None)],
)
def test_transport_requires_explicit_owned_configuration(
    owned_port: FakeOwnedSerial,
    port: str | None,
    timeout: float | None,
    baudrate: int | None,
) -> None:
    with pytest.raises(ValueError, match="explicit"):
        SerialTransport(port=port, timeout=timeout, baudrate=baudrate)
    assert owned_port.constructor_calls == []


@pytest.mark.parametrize("operation", ["write", "flush", "read", "reset_input_buffer"])
def test_transport_normalizes_io_failure(
    monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    fake = FakeSerial(b"reply")

    def fail(*args: object) -> None:
        raise OSError("offline")

    monkeypatch.setattr(fake, operation, fail)
    with pytest.raises(CniTransportError) as error:
        SerialTransport(connection=fake).query(b"request", 5)
    assert isinstance(error.value.__cause__, OSError)
    assert "offline" in str(error.value)


def test_serial_write_timeout_has_no_partial_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = FakeSerial()

    def fail(data: bytes) -> int:
        raise serial.SerialTimeoutException("offline")

    monkeypatch.setattr(fake, "write", fail)
    with pytest.raises(CniTimeoutError) as error:
        SerialTransport(connection=fake).query(b"request", 5)
    assert error.value.partial_response is None
    assert error.value.expected_size is None
    assert "offline" in str(error.value)
    assert isinstance(error.value.__cause__, serial.SerialTimeoutException)


def test_transport_close_preserves_primary_error(
    owned_port: FakeOwnedSerial,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail() -> None:
        raise OSError("close failed")

    monkeypatch.setattr(owned_port, "close", fail)
    transport = SerialTransport("COM7", timeout=1.0, baudrate=9600)
    with pytest.raises(RuntimeError, match="primary") as error, transport:
        raise RuntimeError("primary")
    assert any("Serial cleanup also failed" in note for note in error.value.__notes__)
    with pytest.raises(CniTransportError, match="Serial close failed"):
        transport.close()


def test_transport_explicit_lifecycle(owned_port: FakeOwnedSerial) -> None:
    transport = SerialTransport("COM7", timeout=1.0, baudrate=9600)
    transport.open()
    transport.close()
    assert (owned_port.open_calls, owned_port.close_calls) == (1, 1)

    injected = SerialTransport(connection=owned_port)
    injected.open()
    injected.close()
    assert (owned_port.open_calls, owned_port.close_calls) == (1, 1)


@pytest.mark.parametrize("baudrate", [9600, 115200])
def test_owned_transport_configures_baudrate(
    owned_port: FakeOwnedSerial, baudrate: int
) -> None:
    SerialTransport("COM7", timeout=1.25, baudrate=baudrate)
    assert len(owned_port.constructor_calls) == 1
    options = owned_port.constructor_calls[0]
    assert options["baudrate"] == baudrate
    assert options["timeout"] == options["write_timeout"] == 1.25


@pytest.mark.parametrize("baudrate", [0, -1, True])
def test_owned_transport_rejects_invalid_baudrate(baudrate: int) -> None:
    with pytest.raises(ValueError):
        SerialTransport("COM7", timeout=1.0, baudrate=baudrate)


@pytest.mark.parametrize("exclusive", [None, True, False])
def test_owned_exclusive_policy(
    owned_port: FakeOwnedSerial, exclusive: bool | None
) -> None:
    import os

    SerialTransport("COM7", timeout=1.0, baudrate=9600, exclusive=exclusive)
    assert len(owned_port.constructor_calls) == 1
    options = owned_port.constructor_calls[0]
    expected = (
        (True if os.name == "posix" else None) if exclusive is None else exclusive
    )
    assert options["exclusive"] is expected


@pytest.mark.parametrize("reply", [b"reply", b"re", b""])
def test_query_reads_once_without_mutating_timeouts(reply: bytes) -> None:
    class Connection(FakeSerial):
        def __init__(self) -> None:
            super().__init__(reply)
            self.read_sizes: list[int] = []

        def read(self, size: int) -> bytes:
            self.read_sizes.append(size)
            assert self.timeout == 2.0
            assert self.write_timeout == 2.0
            return super().read(size)

    connection = Connection()
    transport = SerialTransport(connection=connection)
    if len(reply) == 5:
        assert transport.query(b"request", 5) == reply
    else:
        with pytest.raises(CniTimeoutError) as caught:
            transport.query(b"request", 5)
        assert caught.value.partial_response == reply
    assert connection.read_sizes == [5]
    assert connection.writes == [b"request"]
    assert connection.reset_calls == connection.flush_calls == 1
