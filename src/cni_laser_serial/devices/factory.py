"""Construct configured FL-CW devices while keeping session ownership external."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from ..protocols.session import FLCWSession
from ..transports.serial import SerialConnection
from .flcw.device import DEFAULT_TIMEOUT_S, FLCWLaser
from .flcw.models import FL_XXXX_CW
from .flcw.spec import LaserSpec


@contextmanager
def open_device(
    port: str | None = None,
    *,
    model: str | LaserSpec = FL_XXXX_CW,
    timeout: float | None = None,
    connection: SerialConnection | None = None,
    exclusive: bool | None = None,
) -> Iterator[FLCWLaser]:
    """Open an explicit port or borrow a connection, without register operations."""
    spec = model if isinstance(model, LaserSpec) else LaserSpec(model=model)
    if connection is None and timeout is None:
        timeout = DEFAULT_TIMEOUT_S
    session = FLCWSession(
        port,
        timeout=timeout,
        connection=connection,
        exclusive=exclusive,
    )
    device = FLCWLaser(session, spec)
    with session:
        yield device
