# CNI Laser Serial

Unofficial Python library and CLI for serial communication with CNI FL-CW laser
controllers. Hardware-tested on **FL-1064-CW-20W** with a Prolific PL2303GT
USB–RS232 adapter on Linux/WSL2. Other configurations are unverified.

## Installation

Python 3.14 or later is required (3.14 is the tested runtime).
Install the tagged release from GitHub:

```sh
python -m pip install 'git+https://github.com/wojzwo/cni-laser-serial.git@v0.1.0'
```

Or install from a local checkout:

```sh
python -m pip install .
```

## Python API

```python
from cni_laser_serial import FL_1064_CW_20W, open_device

with open_device("/dev/ttyUSB0", model=FL_1064_CW_20W) as laser:
    print(laser.info.spec)
    print(laser.get_state())
```

Pass a model name or `LaserSpec`; recognized metadata is filled automatically.
Opening performs no controller commands. The actual port must be specified;
FL-CW uses 115200 baud, 8N1 and a default 2-second read/write timeout.
Use `get_enabled()` and `get_power()` to read individual registers;
`get_state()` reads both sequentially. `set_enabled()` and `set_power()`
write the software registers. See the [API reference](docs/api.md) for details.

## CLI

Commands preview their wire requests without opening a port. To transmit,
provide `--port` and `--execute` before the subcommand:

```sh
cni-laser-serial ports
cni-laser-serial state
cni-laser-serial --port /dev/ttyUSB0 --execute state
```

| Command | Operation |
| --- | --- |
| `ports` | List local serial ports |
| `enabled` | Read ENABLED (0/1) |
| `power` | Read POWER (1–100) |
| `state` | Read both registers |
| `set-power VALUE` | Write POWER (1–100) |
| `off` | Request software OFF |
| `on` | Request software ON; interactive confirmation required |
| `init` | Request OFF and minimum power, then verify registers |

`--help` and `--version` do not require hardware. Exit codes: `0` success,
`1` handled runtime error, `2` invalid arguments or declined ON confirmation.
Preview and execution output show planned requests, not a transmission trace;
initialization stops on the first failure. ON requires confirmation before
opening the port. No retries or recovery are automatic.

## Safety and compatibility

This software is provided AS IS, without warranty. It is not a safety-rated
controller. Software OFF, acknowledgments and register readback do not verify
optical shutdown. Use independent interlocks and an emergency stop, and follow
the manufacturer's instructions. A failed write may have taken effect.

## Documentation

- [Python API](docs/api.md)
- [Manufacturer model catalog and verified configurations](docs/models.md)
- [Wire protocol, timing and transport](docs/protocol.md)
- [Development, diagnostics and release](docs/development.md)

## Acknowledgments

Thanks to CNI Laser (Changchun New Industries Optoelectronics Tech. Co., Ltd.)
for supplying the technical documentation used to implement the protocol.
The individually supplied protocol PDF is not redistributed. This independent
project is not affiliated with or endorsed by CNI Laser and does not grant
rights to CNI documentation.
