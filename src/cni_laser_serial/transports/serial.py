"""Synchronous exact-byte pyserial transport."""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from types import TracebackType
from typing import Annotated, Protocol, Self

import serial
from pydantic import Field, StringConstraints, TypeAdapter

from ..core.validation import PlainInt
from ..exceptions import CniLaserError, CniTimeoutError, CniTransportError

SerialPort = Annotated[
    str, StringConstraints(strict=True, strip_whitespace=True, min_length=1)
]
SerialTimeout = Annotated[float, Field(strict=True, gt=0, allow_inf_nan=False)]
PositiveInt = Annotated[PlainInt, Field(gt=0)]

_PORT_ADAPTER: TypeAdapter[SerialPort] = TypeAdapter(SerialPort)
_TIMEOUT_ADAPTER: TypeAdapter[SerialTimeout] = TypeAdapter(SerialTimeout)
_POSITIVE_INT_ADAPTER: TypeAdapter[PositiveInt] = TypeAdapter(PositiveInt)


@contextmanager
def _serial_operation(operation: str) -> Iterator[None]:
    """Normalize only errors arising from the underlying serial operation."""
    try:
        yield
    except CniLaserError:
        raise
    except serial.SerialTimeoutException as exc:
        raise CniTimeoutError(f"{operation} timed out: {exc}") from exc
    except OSError as exc:
        raise CniTransportError(f"{operation} failed: {exc}") from exc


def _create_serial(
    port: str, *, timeout: float, baudrate: int, exclusive: bool | None
) -> serial.Serial:
    """Configure an unopened owned serial connection with explicit line parameters."""
    with _serial_operation("Serial configuration"):
        device = serial.Serial(
            port=None,
            baudrate=baudrate,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=timeout,
            write_timeout=timeout,
            xonxoff=False,
            rtscts=False,
            dsrdtr=False,
            exclusive=(True if os.name == "posix" else None)
            if exclusive is None
            else exclusive,
        )
        device.port = port
        device.dtr = False
        device.rts = False
    return device


class SerialConnection(Protocol):
    """Only the serial methods needed by this driver and its test doubles."""

    def reset_input_buffer(self) -> None: ...

    def write(self, data: bytes, /) -> int | None: ...

    def flush(self) -> None: ...

    def read(self, size: int) -> bytes: ...


class SerialTransport:
    """Open a serial port and exchange exact byte counts without decoding frames."""

    def __init__(
        self,
        port: str | None = None,
        *,
        timeout: float | None = None,
        baudrate: int | None = None,
        exclusive: bool | None = None,
        connection: SerialConnection | None = None,
    ) -> None:
        """Use a supplied connection or configure a port owned by this transport.

        An injected connection keeps its own configuration and lifecycle;
        port, timeout, baudrate and exclusive must be omitted for a borrowed port.
        Owned ports require an explicit port, timeout and baudrate.
        Owned POSIX ports request advisory exclusivity by default.
        The caller must configure finite timeouts on injected connections.
        """
        if exclusive is not None and not isinstance(exclusive, bool):
            raise TypeError("exclusive must be bool or None")
        self._owned_serial: serial.Serial | None = None
        self._serial: SerialConnection

        if connection is not None:
            if any(value is not None for value in (port, timeout, baudrate, exclusive)):
                raise ValueError(
                    "port, timeout, baudrate and exclusive cannot be combined with connection"
                )
            self._serial = connection
            return

        if port is None:
            raise ValueError(
                "An explicit serial port is required for an owned connection"
            )
        if timeout is None or baudrate is None:
            raise ValueError("Owned connections require explicit timeout and baudrate")
        validated_port = _PORT_ADAPTER.validate_python(port)
        timeout = _TIMEOUT_ADAPTER.validate_python(timeout)
        baudrate = _POSITIVE_INT_ADAPTER.validate_python(baudrate)

        device = _create_serial(
            validated_port, timeout=timeout, baudrate=baudrate, exclusive=exclusive
        )
        self._owned_serial = device
        self._serial = device

    @property
    def endpoint(self) -> str | None:
        """Configured endpoint of the owned port; injected connections are opaque."""
        return self._owned_serial.port if self._owned_serial is not None else None

    def open(self) -> None:
        """Open only the connection owned by this transport."""
        if self._owned_serial is not None:
            with _serial_operation("Serial open"):
                self._owned_serial.open()

    def close(self) -> None:
        """Close only the connection owned by this transport."""
        if self._owned_serial is not None:
            with _serial_operation("Serial close"):
                self._owned_serial.close()

    def __enter__(self) -> Self:
        self.open()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        try:
            self.close()
        except CniLaserError as close_error:
            if exc is None:
                raise
            exc.add_note(f"Serial cleanup also failed: {close_error}")

    def write(self, data: bytes) -> None:
        """Write all supplied bytes and flush the output buffer."""
        with _serial_operation("Serial write or flush"):
            written = self._serial.write(data)
            if written is None:
                raise CniTransportError("Serial write returned no byte count")
            if written != len(data):
                raise CniTransportError(
                    f"Partial serial write: {written}/{len(data)} bytes"
                )
            self._serial.flush()

    def read(self, size: int) -> bytes:
        """Read exactly size bytes or preserve a short response in the exception."""
        size = _POSITIVE_INT_ADAPTER.validate_python(size)
        with _serial_operation("Serial read"):
            raw = self._serial.read(size)
        if len(raw) != size:
            raise CniTimeoutError(
                f"Expected {size} response bytes, received {len(raw)}",
                partial_response=raw,
                expected_size=size,
            )
        return raw

    def query(self, request: bytes, response_size: int) -> bytes:
        """Discard queued input, write once and read the expected byte count."""
        response_size = _POSITIVE_INT_ADAPTER.validate_python(response_size)
        with _serial_operation("Serial input reset"):
            self._serial.reset_input_buffer()
        self.write(request)
        return self.read(response_size)
