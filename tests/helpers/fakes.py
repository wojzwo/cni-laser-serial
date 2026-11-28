"""Deterministic serial and clock fakes for offline regression tests."""

from __future__ import annotations


class FakeSerial:
    """Return queued responses in request order without opening hardware."""

    def __init__(self, *responses: bytes, written: int | None = None) -> None:
        self.responses = list(responses)
        self.written = written
        self.writes: list[bytes] = []
        self.timeout: float | None = 2.0
        self.write_timeout: float | None = 2.0
        self.buffer = bytearray()
        self.reset_calls = 0
        self.flush_calls = 0

    def reset_input_buffer(self) -> None:
        self.reset_calls += 1
        self.buffer.clear()

    def write(self, data: bytes) -> int:
        self.writes.append(data)
        written = len(data) if self.written is None else self.written
        if written == len(data) and self.responses:
            self.buffer.extend(self.responses.pop(0))
        return written

    def flush(self) -> None:
        self.flush_calls += 1

    def read(self, size: int) -> bytes:
        result = bytes(self.buffer[:size])
        del self.buffer[:size]
        return result


class FakeOwnedSerial(FakeSerial):
    """Simulate a port created and managed by SerialTransport."""

    def __init__(self) -> None:
        super().__init__()
        self.port: str | None = None
        self.constructor_calls: list[dict[str, object]] = []
        self.dtr = True
        self.rts = True
        self.open_calls = 0
        self.close_calls = 0

    def open(self) -> None:
        self.open_calls += 1

    def close(self) -> None:
        self.close_calls += 1


class FakeClock:
    """Advance monotonic time only when a test requests it."""

    def __init__(self) -> None:
        self.now = 10.0
        self.waits: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, delay: float) -> None:
        self.waits.append(delay)
        self.now += delay
