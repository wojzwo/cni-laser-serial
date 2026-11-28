# Python API

## Device construction

```python
from cni_laser_serial import LaserSpec, open_device

spec = LaserSpec(model="FL-1080-CW-20W")
with open_device("/dev/ttyUSB0", model=spec) as laser:
    print(laser.info)
```

`open_device()` owns its session and performs no register operations on open.
The `model` argument accepts a string or immutable `LaserSpec` (default:
`FL_XXXX_CW`). Use the spec for explicit metadata; there are no separate
metadata arguments. Missing fields are resolved automatically before I/O.
For example, `model="FL-488-CW-250mW"` yields 488 nm and 0.25 W; an unknown
fragment remains `None`. Explicit wavelength and power override name inference.
See [models](models.md) for the catalog and verified presets.

| Member | Contract |
| --- | --- |
| `info.spec`, `info.port` | Immutable resolved metadata and owned endpoint (or `None`) |
| `info.matches_verified_model` | Nominal model match only; not hardware or enclosure identification |
| `get_enabled()` | `EnabledState` (0/1) |
| `set_enabled(value)` | Accepts bool or `EnabledState` |
| `enable()`, `disable()` | Request software ON/OFF |
| `get_power()` | Strict integer setting (`PowerSetting`, 1–100) |
| `set_power(value)` | Accepts an integer in 1–100 |
| `get_state()` | `FLCWState`; two sequential, non-atomic reads |

SET methods return `None` after a valid positive ACK. `initialize_device(laser)`
is a separate, explicit write procedure returning `FLCWState`; see its
[sequence](protocol.md#initialization). Power is a controller setting, not a
measurement. `EnabledState.from_int()` / `.from_bool()` and `.to_int()` /
`.to_bool()` convert between representations.

## Sessions and ownership

```python
from cni_laser_serial import FLCWLaser
from cni_laser_serial.protocols.session import FLCWSession

with FLCWSession("/dev/ttyUSB0", timeout=2.0) as session:
    laser = FLCWLaser(session)
    print(laser.get_power())
```

The device borrows the session; the caller opens and closes it. A session
accepts typed `Fields.ENABLED` and `Fields.POWER` from `cni_laser_serial.types`.
`session.transaction()` serializes an explicit sequence on that session.
Communication failures are reported through exceptions, not a session status flag.

For an owned connection, `open_device()` defaults to a 2-second timeout;
`FLCWSession` requires it explicitly. `exclusive=None` requests POSIX advisory
exclusive access; `False` opts out. For a borrowed connection use
`open_device(connection=connection)` or `FLCWSession(connection=connection)`.
Do not combine a borrowed connection with owned-port options. The caller must
configure finite timeouts, exclusive access and manage its lifecycle.
The lower-level `SerialTransport` and `SerialConnection` are available from
`cni_laser_serial.transports`; an owned transport requires port, baudrate and timeout.

## Errors

Invalid local values raise validation errors before transmission. Communication
and initialization errors derive from `CniLaserError`:

| Exception | Meaning |
| --- | --- |
| `CniTimeoutError` | Read/write timeout; short reads expose `partial_response` and `expected_size` |
| `CniTransportError` | Serial I/O failure |
| `CniProtocolError` | Invalid reply; decoded-response failures expose `raw_response` |
| `CniCommandRejectedError` | Valid negative acknowledgment |
| `CniInitializationError` | Initialization rejected or readback mismatch |

Wrapped communication errors preserve the original exception as their cause
and include its message. No implicit retry, recovery or readback is performed. See [protocol](protocol.md)
for timing and synchronization limits. Internal wire classes and constants are
not the stable device API.
