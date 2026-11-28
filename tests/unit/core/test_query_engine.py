"""The fixed-response query engine is independent of the CNI wire format."""

from typing import assert_type

import pytest

from cni_laser_serial.core.query import PreparedQuery, QueryEngine
from cni_laser_serial.exceptions import (
    CniCommandRejectedError,
    CniProtocolError,
    CniTimeoutError,
)


class _ByteExchange:
    def __init__(self, reply: bytes) -> None:
        self.reply = reply
        self.calls: list[tuple[bytes, int]] = []
        self.error: CniTimeoutError | None = None

    def query(self, request: bytes, response_size: int) -> bytes:
        self.calls.append((request, response_size))
        if self.error is not None:
            raise self.error
        return self.reply


def _decode_number(raw: bytes) -> int:
    if not raw.isdigit():
        raise CniProtocolError("Not an ASCII number")
    return int(raw)


def _decode_ack(raw: bytes) -> None:
    if raw != b"Y":
        raise CniCommandRejectedError("Rejected")


def test_query_engine_supports_unrelated_wire_format() -> None:
    transport = _ByteExchange(b"42")
    engine = QueryEngine(transport)
    query = PreparedQuery(b"READ", 2, _decode_number)
    assert assert_type(engine.execute(query), int) == 42
    assert transport.calls == [(b"READ", 2)]


def test_query_engine_propagates_rejection_and_allows_next_query() -> None:
    transport = _ByteExchange(b"Y")
    engine = QueryEngine(transport)
    query = PreparedQuery(b"WRITE", 1, _decode_ack)
    engine.execute(query)
    transport.reply = b"N"
    with pytest.raises(CniCommandRejectedError):
        engine.execute(query)
    transport.reply = b"Y"
    engine.execute(query)


def test_query_engine_preserves_transport_exception_and_partial_data() -> None:
    transport = _ByteExchange(b"42")
    engine = QueryEngine(transport)
    query = PreparedQuery(b"READ", 2, _decode_number)
    engine.execute(query)
    error = CniTimeoutError("Short read", partial_response=b"4", expected_size=2)
    transport.error = error
    with pytest.raises(CniTimeoutError) as caught:
        engine.execute(query)
    assert caught.value is error
    assert caught.value.partial_response == b"4"


def test_query_engine_preserves_malformed_responses() -> None:
    transport = _ByteExchange(b"42")
    engine = QueryEngine(transport)
    query = PreparedQuery(b"READ", 2, _decode_number)
    engine.execute(query)
    transport.reply = b"XX"
    with pytest.raises(CniProtocolError, match="raw response: 58 58") as caught:
        engine.execute(query)
    assert caught.value.raw_response == b"XX"
    assert isinstance(caught.value.__cause__, CniProtocolError)
    assert transport.calls == [(b"READ", 2), (b"READ", 2)]


def test_plain_decoder_error_propagates() -> None:
    transport = _ByteExchange(b"42")
    engine = QueryEngine(transport)
    query = PreparedQuery(b"READ", 2, int)
    assert engine.execute(query) == 42
    transport.reply = b"XX"
    with pytest.raises(ValueError):
        engine.execute(query)
    transport.reply = b"17"
    assert engine.execute(query) == 17


def test_unexpected_transport_error_propagates() -> None:
    class Exchange(_ByteExchange):
        def query(self, request: bytes, response_size: int) -> bytes:
            if self.reply == b"FAIL":
                raise OSError("Unexpected transport failure")
            return super().query(request, response_size)

    transport = Exchange(b"42")
    engine = QueryEngine(transport)
    query = PreparedQuery(b"READ", 2, int)
    assert engine.execute(query) == 42
    transport.reply = b"FAIL"
    with pytest.raises(OSError, match="Unexpected transport failure"):
        engine.execute(query)
