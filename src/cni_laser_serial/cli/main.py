"""Command-line interface for CNI FL-CW serial laser controllers."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from importlib.metadata import PackageNotFoundError, version

import serial
from serial.tools import list_ports

from ..devices.factory import open_device
from ..devices.flcw.device import FLCWLaser
from ..devices.flcw.initialization import initialize_device
from ..exceptions import CniLaserError
from ..protocols.commands import GetCommand, SetCommand
from ..types import (
    POWER_SETTING_ADAPTER,
    POWER_SETTING_MAX,
    POWER_SETTING_MIN,
    EnabledState,
    Fields,
)


def _primitive_command(
    action: str, power: int | None
) -> tuple[bytes, Callable[[FLCWLaser], tuple[str, ...] | None]]:
    """Pair each primitive preview frame with its explicit device operation."""
    if action == "enabled":
        return GetCommand(Fields.ENABLED).encode_request(), lambda laser: (
            f"Control field: {int(laser.get_enabled())}",
            "Control register is not independent optical emission feedback.",
        )
    if action == "power":
        return GetCommand(Fields.POWER).encode_request(), lambda laser: (
            f"Power setting: {laser.get_power()}",
        )
    if action == "set-power" and power is not None:
        return (
            SetCommand(Fields.POWER).encode_request(power),
            lambda laser: laser.set_power(power),
        )
    if action in {"on", "off"}:
        state = EnabledState.ON if action == "on" else EnabledState.OFF
        return (
            SetCommand(Fields.ENABLED).encode_request(state),
            lambda laser: laser.set_enabled(state),
        )
    raise ValueError(f"Unsupported command or missing value: {action}")


def _plan(
    action: str, power: int | None
) -> tuple[tuple[bytes, ...], Callable[[FLCWLaser], tuple[str, ...] | None]]:
    """Prepare preview frames and the operation once, without contacting the device."""
    if action in {"state", "init"}:
        steps: tuple[tuple[str, int | None], ...] = (
            ("enabled", None),
            ("power", None),
        )
        if action == "init":
            steps = (
                ("enabled", None),
                ("off", None),
                ("set-power", POWER_SETTING_MIN),
                *steps,
            )
        requests = tuple(_primitive_command(name, value)[0] for name, value in steps)
        return requests, lambda laser: _state_lines(laser, initialize=action == "init")
    request, operation = _primitive_command(action, power)
    return (request,), operation


def _power_argument(value: str) -> int:
    try:
        return POWER_SETTING_ADAPTER.validate_python(int(value))
    except (TypeError, ValueError) as exc:
        raise argparse.ArgumentTypeError(
            f"Power setting must be {POWER_SETTING_MIN}..{POWER_SETTING_MAX}"
        ) from exc


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cni-laser-serial",
        description="Unofficial CNI laser control over binary RS-232.",
    )
    parser.add_argument(
        "--port", help="Serial port (required with --execute for controller commands)."
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Transmit to the controller (otherwise preview).",
    )
    try:
        installed_version = version("cni-laser-serial")
    except PackageNotFoundError:
        installed_version = "unknown"
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {installed_version}"
    )

    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("ports", help="List available serial ports.")
    commands.add_parser("enabled", help="Read software control register (0/1).")
    commands.add_parser("power", help="Read displayed setting (1..100).")
    setting = commands.add_parser("set-power", help="Set displayed setting (1..100).")
    setting.add_argument("value", type=_power_argument)
    commands.add_parser("off", help="Request software OFF; not an emergency stop.")
    commands.add_parser("on", help="Request ON; interactive confirmation required.")
    commands.add_parser("state", help="Read ENABLED and POWER without writing.")
    commands.add_parser(
        "init",
        help="Probe ENABLED, request OFF and minimum power, then verify registers.",
    )
    return parser


def _list_ports() -> None:
    detected = sorted(list_ports.comports())
    if not detected:
        print("No serial ports detected.")
    for device in detected:
        identity = (
            f" [{device.vid:04X}:{device.pid:04X}]"
            if device.vid is not None and device.pid is not None
            else ""
        )
        print(f"{device.device}: {device.description}{identity}")


def _state_lines(laser: FLCWLaser, *, initialize: bool) -> tuple[str, ...]:
    state = initialize_device(laser) if initialize else laser.get_state()
    lines = (
        f"Control field: {int(state.enabled)}",
        f"Power setting: {state.power}",
    )
    if initialize:
        return (
            *lines,
            "Software OFF and minimum power setting confirmed by register readback.",
            "Field readback is not independent optical emission feedback.",
        )
    return (*lines, "Field readback is not independent optical emission feedback.")


def _confirm_on() -> bool:
    if not sys.stdin.isatty():
        print("Error: ON requires an interactive terminal", file=sys.stderr)
        return False
    try:
        answer = input("Enable laser emission? [y/N]: ")
    except EOFError, KeyboardInterrupt:
        print("Cancelled; no command transmitted.", file=sys.stderr)
        return False
    if answer.strip().lower() not in {"y", "yes"}:
        print("Cancelled; no command transmitted.")
        return False
    return True


def _perform(port: str | None, execute: bool, action: str, power: int | None) -> int:
    if execute and (port is None or not port.strip()):
        print("Error: --port is required with --execute", file=sys.stderr)
        return 2
    requests, operation = _plan(action, power)
    for index, request in enumerate(requests, start=1):
        label = "planned" if execute else "preview"
        print(f"TX ({label} {index}/{len(requests)}): {request.hex(' ').upper()}")

    if action == "init":
        print(
            "Later steps require a valid ENABLED read and successful SET acknowledgments."
        )
    if not execute:
        print("Preview only; no serial connection opened. Add --execute to transmit.")
        return 0

    if action == "on" and not _confirm_on():
        return 2

    with open_device(port) as laser:
        lines = operation(laser)
    if lines is None:
        lines = ("Controller response: OK! This does not verify optical output.",)
    print("\n".join(lines))
    return 0


def main(argv: list[str] | None = None) -> int:
    """Console entry point with a numeric exit status."""
    try:
        args = _parser().parse_args(argv)
    except SystemExit as exc:
        if isinstance(exc.code, int):
            return exc.code
        return 0 if exc.code is None else 1

    try:
        if args.command == "ports":
            _list_ports()
            return 0
        power = args.value if args.command == "set-power" else None
        return _perform(args.port, args.execute, args.command, power)
    except (
        CniLaserError,
        serial.SerialException,
        OSError,
        ValueError,
        RuntimeError,
    ) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
