"""Validated domain values and wire payload conversion."""

from collections.abc import Callable
from dataclasses import dataclass
from struct import error as StructError

from pydantic import TypeAdapter

from ..exceptions import CniProtocolError


@dataclass(frozen=True, slots=True)
class DataCodec[T]:
    """Validate domain values and translate between them and wire bytes."""

    name: str
    adapter: TypeAdapter[T]
    pack: Callable[[T], bytes]
    unpack: Callable[[bytes], object]

    def validate(self, value: object) -> T:
        return self.adapter.validate_python(value, strict=True)

    def encode(self, value: object) -> bytes:
        validated = self.validate(value)
        try:
            return self.pack(validated)
        except StructError as exc:
            raise ValueError(f"Invalid {self.name} value: {exc}") from exc

    def decode(self, raw: bytes) -> T:
        if not isinstance(raw, bytes):
            raise TypeError("raw must be bytes")
        try:
            return self.validate(self.unpack(raw))
        except (StructError, ValueError) as exc:
            raise CniProtocolError(f"Invalid {self.name} payload: {exc}") from exc
