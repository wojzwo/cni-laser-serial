"""Execute prepared queries without knowing their wire protocol."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from ..exceptions import CniProtocolError


@dataclass(frozen=True, slots=True)
class PreparedQuery[T]:
    """Encoded request and bound domain-value decoder."""

    request: bytes
    response_size: int
    decode_response: Callable[[bytes], T]


class QueryTransport(Protocol):
    """Byte exchange required by the query engine."""

    def query(self, request: bytes, response_size: int) -> bytes: ...


class QueryEngine:
    """Execute prepared queries and decode each response once."""

    def __init__(self, transport: QueryTransport) -> None:
        self._transport = transport

    def execute[T](self, query: PreparedQuery[T]) -> T:
        response = self._transport.query(query.request, query.response_size)
        try:
            return query.decode_response(response)
        except CniProtocolError as exc:
            raise CniProtocolError(
                f"{exc}; raw response: {response.hex(' ') or '<empty>'}",
                raw_response=response,
            ) from exc
