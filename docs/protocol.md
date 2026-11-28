# CNI FL-CW RS-232 protocol

Verified on **FL-1064-CW-20W** only. Other family members have not been tested. The controller uses **115200 8N1** and binary messages, not ASCII lines.

## PC request — GET / SET

| Byte(s) | Value | Meaning |
| --- | --- | --- |
| 0 | `53` | Start |
| 1 | `0A` | Length: 10 bytes |
| 2 | `00` / `01` | Channel: control / setting |
| 3 | `00` / `01` | Operation: GET / SET |
| 4–7 | 4 bytes | Unsigned 32-bit value, big-endian; zero for GET |
| 8 | 1 byte | `sum(bytes[0:8]) & 0xFF` |
| 9 | `0D` | End (already included; no extra CR/LF) |

The checksum is a **byte sum modulo 256**, not a CRC.

```text
GET control:    53 0A 00 00 00 00 00 00 5D 0D
GET setting:    53 0A 01 00 00 00 00 00 5E 0D
SET control 0:  53 0A 00 01 00 00 00 00 5E 0D
SET control 1:  53 0A 00 01 00 00 00 01 5F 0D
SET setting 1:  53 0A 01 01 00 00 00 01 60 0D
```

## Controller response

- **GET:** 10 bytes, start `41`, channel, operation `00`, four data bytes, checksum, end `0D`.
- **SET success:** `41 07 4F 4B 21 03 0D` (the observed `OK!` reply).
- **SET error:** `41 07 45 52 52 31 0D` (`ERR` status, followed by checksum `31`).

The manufacturer's generic diagram lists **9 bytes** for SET responses and `53` as GET response start. Both conflict with documented examples and real replies from the tested controller: SET responses have **7 bytes**, and GET replies start with `41`. The error response encodes the ASCII status `ERR` (`45 52 52`); its next byte `31` is a checksum. The success response checksum `03` is correct: `(0x41 + 0x07 + 0x4F + 0x4B + 0x21) & 0xFF = 0x03`. The implementation matches complete known SET responses exactly.

| Channel | GET | SET |
| --- | --- | --- |
| `00` | Software control register (`0` / `1`) | Request OFF (`0`) or ON (`1`) |
| `01` | Displayed setting (`1`–`100`) | Set displayed setting (`1`–`100`) |

The control register and an `OK!` acknowledgment do **not** independently verify optical emission or absence of light.

## Transport and timing

`SerialTransport` owns its created pySerial connection or borrows a configured
one. The transport uses 8N1 without flow control. For each transaction:

1. Validate expected response length, then reset queued input.
2. Write the request once, check the byte count and flush.
3. Read the expected size once (10 bytes for GET, 7 for SET).
4. Validate the complete response, including header, checksum and payload.

Short reads raise `CniTimeoutError`, including partial bytes; a complete 7-byte
ACK in response to GET is still a timeout, not a validated GET response.
Write timeouts do not carry partial response bytes. No second read is attempted.
Read and write each have their configured timeout; `flush()` can block outside
those limits. There is no hard transaction deadline. Cleanup errors do not mask
an existing exception.

The tested controller timed out on immediate GET after SET. The session waits
500 ms from a successful SET response (or failure with uncertain outcome) before
the next GET. A negative ACK or local validation failure does not start a new
interval or clear a pending one. Reopening the same session preserves the
pending interval. Consecutive GETs and SETs are not delayed by this guard.
The interval is an empirical workaround, not a manufacturer guarantee.

A reentrant lock serializes operations within one session, not across sessions.
POSIX exclusivity is advisory. ACKs lack transaction and channel identifiers;
input reset removes queued bytes, not future arrivals. A delayed ACK can be
misattributed, and reopening or a successful query does not prove synchronization.
The caller must handle failures. No automatic retries or resynchronization.

## Initialization

Opening sends no commands. `initialize_device(laser)` performs GET ENABLED,
SET ENABLED=0, SET POWER=1, GET ENABLED and GET POWER, with required ACKs and
final register verification. It stops on the first failure; a failed initial
GET sends no SET. The post-SET GET guard applies. This is not optical shutdown.

## Diagnostics

On an authorized, exclusively controlled bench, run read-only GET diagnostics:

```sh
uv run python tools/serial_diagnostics.py --port /dev/ttyUSB0 --samples 100 --raw
uv run python tools/serial_diagnostics.py --port /dev/ttyUSB0 --timeout 0.005 --late-window 2
```

Normal mode stops on the first failure and reports latency statistics;
`--raw` includes samples. Late-window mode sends one ENABLED GET and observes
up to 4096 trailing bytes, without additional requests. Offsets are host
observation times; the example short timeout is exploratory, not a validated
requirement. Observed maxima are not guaranteed bounds.
