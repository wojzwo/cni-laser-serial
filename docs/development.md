# Development

Use Python 3.14 and [uv](https://docs.astral.sh/uv/) from the repository root.

```sh
uv sync --locked
uv run --locked ruff check src tests tools
uv run --locked ruff format --check src tests tools
uv run --locked mypy
uv run --locked pytest
```

Binary frame models use Pydantic for validation and Python's standard-library
`struct` for fixed-width layouts. Shared wire vectors live in
`tests/fixtures/frames.toml`; tests use named byte constants from
`tests/helpers/frames.py`. Keep these vectors independent of the production
encoder and checksum implementation. Test-specific malformed data can stay
next to the assertion it exercises. The pytest configuration treats all
`DeprecationWarning` subclasses as errors.

Linux PTY integration tests use a scripted controller, not physical hardware.
They are skipped on unsupported platforms. After changing requirements, run
`uv lock` and commit the updated lockfile.

If the checkout was moved or renamed and console scripts cannot be started,
recreate the local virtual environment with `uv sync --locked --python 3.14`
after removing or moving the old `.venv`. Keep the lockfile unchanged.

## Build and smoke test

Build from a clean, validated commit. Use a fresh output directory so artifacts
from previous builds cannot be confused with the release being prepared.
The following POSIX shell commands do not depend on a hard-coded package version:

```sh
(
    set -eu
    uv lock --check
    mkdir -p dist
    RELEASE_DIR=$(mktemp -d "$PWD/dist/release.XXXXXXXX")
    uv build --python 3.14 --out-dir "$RELEASE_DIR"
    for artifact in "$RELEASE_DIR"/*.whl "$RELEASE_DIR"/*.tar.gz; do
        uv run --isolated --no-project --python 3.14 --with "$artifact" \
            python -I -W error::DeprecationWarning "$PWD/tools/release_check.py"
    done
    cd "$RELEASE_DIR"
    sha256sum *.whl *.tar.gz > SHA256SUMS
    printf 'Release artifacts: %s\n' "$RELEASE_DIR"
)
```

The smoke test checks the installed version, import, `py.typed`, CLI entry
point using offline preview, and fixed VALUE and ACK wire round-trips using
the shared fixture data. The isolated smoke test reads the TOML file directly
without importing the checkout's test modules. It does not open a serial port.
Attach the wheel, sdist and `SHA256SUMS` to the release.

## Release tags

Release tags use `vMAJOR.MINOR.PATCH` and point to validated commits on the
public release branch. The tag must match the package version in `pyproject.toml`.
Do not move published tags. If a separate development history is maintained,
a private `dev/vMAJOR.MINOR.PATCH` tag can identify the source snapshot. The
release and development snapshot must have identical Git trees; publish only
the release tag and release branch to the public repository. Subsequent public
release commits should extend the previous public release commit rather than
replace its history.

## Hardware diagnostics

See [protocol and transport](protocol.md#diagnostics) for read-only
latency and trailing-byte diagnostics. Physical hardware verification is
separate from offline tests; see [models](models.md) for the verified scope.
