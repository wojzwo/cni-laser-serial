"""Smoke-test the installed distribution without accessing hardware."""

from __future__ import annotations

import tomllib
from importlib.metadata import distribution
from pathlib import Path

import cni_laser_serial
from cni_laser_serial.protocols.data import AckMessage
from cni_laser_serial.protocols.frame import AckFrame, ValueFrame

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    dist = distribution("cni-laser-serial")
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    if dist.version != project["version"]:
        raise RuntimeError(f"Unexpected installed version: {dist.version}")

    module_file = cni_laser_serial.__file__
    if module_file is None or Path(module_file).resolve().is_relative_to(ROOT / "src"):
        raise RuntimeError("Expected an installed package, not the source checkout")
    if not (Path(module_file).parent / "py.typed").is_file():
        raise RuntimeError("Installed py.typed is missing")

    entry = next(
        (
            item
            for item in dist.entry_points
            if item.group == "console_scripts" and item.name == "cni-laser-serial"
        ),
        None,
    )
    if entry is None:
        raise RuntimeError("Installed console entry point is missing")
    cli = entry.load()
    if cli(["--version"]) != 0 or cli(["enabled"]) != 0:
        raise RuntimeError("CLI smoke test failed")

    fixture_path = ROOT / "tests" / "fixtures" / "frames.toml"
    frames = tomllib.loads(fixture_path.read_text(encoding="utf-8"))
    value_raw = bytes.fromhex(frames["GET_POWER_ONE_FRAME"])
    value = ValueFrame.decode(value_raw)
    if value.to_value() != 1 or bytes(value) != value_raw:
        raise RuntimeError("Installed VALUE frame round-trip failed")

    ack_raw = bytes.fromhex(frames["ACK_OK_FRAME"])
    ack = AckFrame.decode(ack_raw)
    if ack.to_value() is not AckMessage.OK or bytes(ack) != ack_raw:
        raise RuntimeError("Installed ACK frame round-trip failed")

    print(f"Installed package smoke OK: {dist.version}")


if __name__ == "__main__":
    main()
