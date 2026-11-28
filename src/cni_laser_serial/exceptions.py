"""Typed errors for CNI laser communication and initialization."""


class CniLaserError(Exception):
    """Base class for errors caused by laser communication or operation."""


class CniTimeoutError(CniLaserError, TimeoutError):
    """A serial read or write did not complete within its operation timeout.

    Partial response metadata is available when a byte read returned short.
    Other timeouts (for example, a write timeout) have no such metadata.
    """

    def __init__(
        self,
        message: str,
        *,
        partial_response: bytes | None = None,
        expected_size: int | None = None,
    ) -> None:
        super().__init__(message)
        self.partial_response = partial_response
        self.expected_size = expected_size


class CniProtocolError(CniLaserError, ValueError):
    """The controller sent an invalid or unexpected protocol response."""

    def __init__(self, message: str, *, raw_response: bytes | None = None) -> None:
        super().__init__(message)
        self.raw_response = raw_response


class CniCommandRejectedError(CniLaserError):
    """The controller returned a valid negative acknowledgment."""


class CniTransportError(CniLaserError, OSError):
    """The underlying serial connection failed."""


class CniInitializationError(CniLaserError, RuntimeError):
    """A requested device initialization was rejected or could not be verified."""
