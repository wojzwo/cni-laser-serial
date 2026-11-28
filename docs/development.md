# Development

Use Python 3.14 and [uv](https://docs.astral.sh/uv/) from the repository root.

```sh
uv sync --locked
uv run --locked ruff check src tests tools
uv run --locked ruff format --check src tests tools
uv run --locked mypy
uv run --locked pytest
```

Linux PTY integration tests use a scripted controller, not physical hardware.
They are skipped on unsupported platforms. After changing requirements, run
`uv lock` and commit the updated lockfile.

## Build and smoke test

Use a fresh output directory and the actual artifact names from `uv build`:

```sh
uv lock --check
uv build --python 3.14 --out-dir dist/release
WHEEL="$PWD/dist/release/cni_laser_serial-0.1.0-py3-none-any.whl"
SDIST="$PWD/dist/release/cni_laser_serial-0.1.0.tar.gz"
uv run --isolated --no-project --python 3.14 --with "$WHEEL" python -I "$PWD/tools/release_check.py"
uv run --isolated --no-project --python 3.14 --with "$SDIST" python -I "$PWD/tools/release_check.py"
```

The smoke test checks the installed version, import, `py.typed` and CLI
entry point using offline preview. It does not open a serial port.
Tag only a validated, committed release tree.

## Hardware diagnostics

See [protocol and transport](protocol.md#diagnostics) for read-only
latency and trailing-byte diagnostics. Physical hardware verification is
separate from offline tests; see [models](models.md) for the verified scope.
