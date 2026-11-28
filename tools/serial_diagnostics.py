"""Measure FL-CW GET latency without changing controller registers."""

from __future__ import annotations

import argparse
import json
import math
import sys
from statistics import median
from time import perf_counter, sleep
from typing import Protocol

from cni_laser_serial import CniLaserError, CniTimeoutError
from cni_laser_serial.devices.flcw.device import DEFAULT_TIMEOUT_S
from cni_laser_serial.protocols.commands import GetCommand
from cni_laser_serial.protocols.session import BAUDRATE, FLCWSession
from cni_laser_serial.transports import SerialConnection, SerialTransport
from cni_laser_serial.transports.serial import _create_serial
from cni_laser_serial.types import Fields


def summarize(samples: list[float]) -> dict[str, float | int]:
    """Summarize successful round-trip durations, in milliseconds."""
    ordered = sorted(samples)
    return {
        "count": len(ordered),
        "min_ms": ordered[0],
        "median_ms": median(ordered),
        "p95_ms": ordered[math.ceil(0.95 * len(ordered)) - 1],
        "p99_ms": ordered[math.ceil(0.99 * len(ordered)) - 1],
        "p99_9_ms": ordered[math.ceil(0.999 * len(ordered)) - 1],
        "max_ms": ordered[-1],
    }


def collect(session: FLCWSession, samples: int, interval: float) -> dict[str, list[float]]:
    """Read only; stop immediately on the first communication failure."""
    if type(samples) is not int or samples <= 0:
        raise ValueError("samples must be a positive integer")
    if not math.isfinite(interval) or interval < 0:
        raise ValueError("interval must be finite and non-negative")
    durations: dict[str, list[float]] = {"enabled": [], "power": []}
    for _ in range(samples):
        start = perf_counter()
        session.get(Fields.ENABLED)
        durations["enabled"].append((perf_counter() - start) * 1000)
        if interval:
            sleep(interval)
        start = perf_counter()
        session.get(Fields.POWER)
        durations["power"].append((perf_counter() - start) * 1000)
        if interval:
            sleep(interval)
    return durations


class DiagnosticConnection(SerialConnection, Protocol):
    """A caller-owned connection whose timeout can be changed for observation."""

    timeout: float | None


def observe_delayed_response(
    connection: DiagnosticConnection, window_s: float
) -> dict[str, object]:
    """Send exactly one GET and passively observe trailing bytes, even after timeout."""
    if not math.isfinite(window_s) or window_s <= 0:
        raise ValueError("Observation window must be finite and positive")
    query = GetCommand(Fields.ENABLED).prepare_query(None)
    start = perf_counter()
    status = "success"
    raw: bytes | None = None
    try:
        raw = SerialTransport(connection=connection).query(
            query.request, query.response_size
        )
        query.decode_response(raw)
    except CniTimeoutError as exc:
        if exc.partial_response is None:
            raise
        status = "read_timeout"
        raw = exc.partial_response
    observation_start_ms = (perf_counter() - start) * 1000
    start = perf_counter()
    deadline = start + window_s
    trailing: list[tuple[float, bytes]] = []
    original_timeout = connection.timeout
    try:
        for _ in range(4096):
            remaining = deadline - perf_counter()
            if remaining <= 0:
                break
            connection.timeout = remaining
            data = connection.read(1)
            if not data:
                break
            trailing.append((perf_counter() - start, data))
    finally:
        connection.timeout = original_timeout
    return {
        "status": status,
        "request_hex": query.request.hex(),
        "initial_response_hex": raw.hex() if raw is not None else None,
        "observation_start_ms": observation_start_ms,
        "window_s": window_s,
        "trailing_bytes": [
            {"offset_ms": offset * 1000, "hex": data.hex()}
            for offset, data in trailing
        ],
        "byte_limit_reached": len(trailing) == 4096,
        "limitation": "Host observation times are not wire timestamps or a latency bound.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("--samples", type=int, default=100, help="GET pairs")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_S)
    parser.add_argument("--interval", type=float, default=0.05, help="Seconds between GETs")
    parser.add_argument("--raw", action="store_true", help="Include individual round-trip times")
    parser.add_argument("--exclusive", action=argparse.BooleanOptionalAction, default=None)
    parser.add_argument(
        "--late-window", type=float,
        help="Observe trailing bytes for this many seconds after a single ENABLED GET",
    )
    args = parser.parse_args()
    if not args.port.strip():
        parser.error("--port must not be empty")
    args.port = args.port.strip()
    if args.samples <= 0:
        parser.error("--samples must be positive")
    if not math.isfinite(args.interval) or args.interval < 0:
        parser.error("--interval must be finite and non-negative")
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be finite and positive")

    if args.late_window is not None:
        if not math.isfinite(args.late_window) or args.late_window <= 0:
            parser.error("--late-window must be finite and positive")
        try:
            connection = _create_serial(
                args.port,
                timeout=args.timeout,
                baudrate=BAUDRATE,
                exclusive=args.exclusive,
            )
            with connection:
                report = observe_delayed_response(connection, args.late_window)
        except (CniLaserError, OSError) as exc:
            print(f"Diagnostic stopped: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(report, indent=2))
        return 0

    try:
        with FLCWSession(
            args.port,
            timeout=args.timeout,
            exclusive=args.exclusive,
        ) as session:
            durations = collect(session, args.samples, args.interval)
    except CniLaserError as exc:
        print(f"Diagnostic stopped: {exc}", file=sys.stderr)
        return 1

    print(json.dumps({
        "port": args.port,
        "timeout_s": args.timeout,
        "interval_s": args.interval,
        "exclusive_requested": args.exclusive,
        "measurements": {name: summarize(values) for name, values in durations.items()},
        **({"samples_ms": durations} if args.raw else {}),
        "limitation": "Observed host round-trip times are not a controller latency bound.",
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
