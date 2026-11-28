"""Bounded, scripted Linux PTY controller for real pySerial integration tests."""

from __future__ import annotations

import os
from collections.abc import Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from select import select
from time import monotonic, sleep


@dataclass(frozen=True, slots=True)
class Exchange:
    request: bytes
    chunks: tuple[bytes, ...]


@dataclass(frozen=True, slots=True)
class PtyController:
    master_fd: int
    slave_fd: int
    port: str

    def _read_request(self, size: int) -> bytes:
        deadline = monotonic() + 3.0
        received = bytearray()
        while len(received) < size:
            remaining = deadline - monotonic()
            if remaining <= 0 or not select([self.master_fd], [], [], remaining)[0]:
                raise AssertionError(f"Controller request timed out: {received.hex()}")
            chunk = os.read(self.master_fd, size - len(received))
            if not chunk:
                raise AssertionError("PTY closed before the complete request")
            received.extend(chunk)
        return bytes(received)

    def send(self, data: bytes) -> None:
        # Test frames are tiny; a short write is an emulator failure, not a retry.
        if os.write(self.master_fd, data) != len(data):
            raise AssertionError("Short PTY controller write")

    def wait_for_buffered_input(self) -> None:
        if not select([self.slave_fd], [], [], 3.0)[0]:
            raise AssertionError("Expected queued input on the PTY slave")

    def _serve(self, exchanges: Sequence[Exchange]) -> None:
        for exchange in exchanges:
            request = self._read_request(len(exchange.request))
            if request != exchange.request:
                raise AssertionError(
                    f"Unexpected request: {request.hex()} != {exchange.request.hex()}"
                )
            for index, chunk in enumerate(exchange.chunks):
                if index:
                    sleep(0.02)
                self.send(chunk)

    @contextmanager
    def serve(self, *exchanges: Exchange) -> Iterator[None]:
        """Surface worker failures on normal exit; all reads have finite deadlines."""
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(self._serve, exchanges)
            yield
            future.result()


@contextmanager
def open_pty_controller() -> Iterator[PtyController]:
    master_fd, slave_fd = os.openpty()
    try:
        yield PtyController(master_fd, slave_fd, os.ttyname(slave_fd))
    finally:
        try:
            os.close(master_fd)
        finally:
            os.close(slave_fd)
