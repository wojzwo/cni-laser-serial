"""Typed CNI GET/SET queries and read-after-write timing."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from threading import RLock
from time import monotonic, sleep
from types import TracebackType
from typing import Final, Self

from ..core.fields import Field
from ..core.query import PreparedQuery, QueryEngine
from ..exceptions import CniCommandRejectedError, CniTimeoutError
from ..transports.serial import SerialConnection, SerialTransport
from .commands import GetCommand, SetCommand
from .common import describe_partial_response

BAUDRATE: Final = 115200
GET_AFTER_SET_DELAY_S: Final = 0.5


class FLCWSession:
    """Exchange typed field values without handling wire payloads.

    Operations on this session are serialized; separate sessions are not coordinated.
    """

    def __init__(
        self,
        port: str | None = None,
        *,
        timeout: float | None = None,
        connection: SerialConnection | None = None,
        exclusive: bool | None = None,
    ) -> None:
        """Use explicit port and timeout, or borrow an already configured connection."""
        self._transport = SerialTransport(
            port=port,
            timeout=timeout,
            baudrate=BAUDRATE if connection is None else None,
            connection=connection,
            exclusive=exclusive,
        )
        self._lock = RLock()
        self._next_get_at = 0.0
        self._engine = QueryEngine(self._transport)

    @property
    def endpoint(self) -> str | None:
        """Configured endpoint of the owned transport, if known."""
        return self._transport.endpoint

    def open(self) -> None:
        """Open the owned transport."""
        with self._lock:
            self._transport.open()

    def close(self) -> None:
        """Close the owned transport."""
        with self._lock:
            self._transport.close()

    def __enter__(self) -> Self:
        self.open()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        with self._lock:
            self._transport.__exit__(exc_type, exc, traceback)

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Serialize a sequence of operations on this session."""
        with self._lock:
            yield

    def _query[T](self, query: PreparedQuery[T]) -> T:
        """Exchange a prepared request and decode its response to a domain value."""
        try:
            return self._engine.execute(query)
        except CniTimeoutError as exc:
            if exc.partial_response is None:
                raise
            diagnostic = describe_partial_response(
                exc.partial_response, query.response_size
            )
            raise CniTimeoutError(
                f"{exc}; {diagnostic}; raw response: "
                f"{exc.partial_response.hex(' ') or '<empty>'}",
                partial_response=exc.partial_response,
                expected_size=exc.expected_size,
            ) from exc

    def get[T](self, field: Field[T]) -> T:
        """Read a field value after the required post-SET delay."""
        query = GetCommand(field).prepare_query(None)
        with self._lock:
            remaining = self._next_get_at - monotonic()
            if remaining > 0:
                sleep(remaining)

            return self._query(query)

    def set[T](self, field: Field[T], value: T) -> None:
        """Write a field value; raise if the controller rejects it."""
        query = SetCommand(field).prepare_query(value)
        with self._lock:
            try:
                self._query(query)
            except CniCommandRejectedError:
                # A valid negative acknowledgment does not start a new recovery interval.
                raise
            except BaseException:
                # The controller may have applied the write before communication failed.
                self._next_get_at = monotonic() + GET_AFTER_SET_DELAY_S
                raise
            self._next_get_at = monotonic() + GET_AFTER_SET_DELAY_S
