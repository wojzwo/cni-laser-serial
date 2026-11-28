"""The diagnostic utility only issues read-only requests."""

import pytest

from cni_laser_serial import CniTimeoutError
from cni_laser_serial.protocols.session import FLCWSession
from tests.helpers.fakes import FakeSerial
from tests.helpers.frames import (
    GET_ENABLED_OFF_FRAME,
    GET_ENABLED_REQUEST,
    GET_POWER_ONE_FRAME,
    GET_POWER_REQUEST,
)
from tools.serial_diagnostics import collect, summarize


def test_diagnostics_issues_get_only() -> None:
    fake = FakeSerial(GET_ENABLED_OFF_FRAME, GET_POWER_ONE_FRAME)
    report = collect(FLCWSession(connection=fake), 1, 0.0)
    assert fake.writes == [GET_ENABLED_REQUEST, GET_POWER_REQUEST]
    assert all(len(values) == 1 for values in report.values())


def test_diagnostics_stops_at_first_failure() -> None:
    fake = FakeSerial(b"", GET_POWER_ONE_FRAME)
    with pytest.raises(CniTimeoutError):
        collect(FLCWSession(connection=fake), 2, 0.0)
    assert len(fake.writes) == 1
    assert fake.writes[0][3] == 0


def test_diagnostic_summary() -> None:
    assert summarize([4.0, 1.0, 2.0, 3.0]) == {
        "count": 4,
        "min_ms": 1.0,
        "median_ms": 2.5,
        "p95_ms": 4.0,
        "p99_ms": 4.0,
        "p99_9_ms": 4.0,
        "max_ms": 4.0,
    }


def test_late_diagnostic_never_sends_second_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.helpers.fakes import FakeClock
    from tools import serial_diagnostics
    from tools.serial_diagnostics import observe_delayed_response

    clock = FakeClock()
    fake = FakeSerial(b"\x41", GET_POWER_ONE_FRAME)
    original_read = fake.read

    def read(size: int) -> bytes:
        if not fake.buffer and len(fake.writes) == 1:
            return b""
        result = original_read(size)
        if size == 10:
            fake.buffer.extend(b"\x0a\x00")
        return result

    monkeypatch.setattr(serial_diagnostics, "perf_counter", clock.monotonic)
    monkeypatch.setattr(fake, "read", read)
    report = observe_delayed_response(fake, 1.0)
    assert report["status"] == "read_timeout"
    assert report["initial_response_hex"] == "41"
    assert report["trailing_bytes"] == [
        {"offset_ms": 0.0, "hex": "0a"},
        {"offset_ms": 0.0, "hex": "00"},
    ]
    assert len(fake.writes) == 1
    assert fake.reset_calls == 1
    assert fake.responses == [GET_POWER_ONE_FRAME]
