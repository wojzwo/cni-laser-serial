"""Shared fixed-width PDC Struct binary models."""

from typing import Annotated, ClassVar, Self, TypeVar

from pdc_struct import ByteOrder, StructConfig, StructMode, StructModel
from pdc_struct.exc import StructUnpackError
from pydantic import ConfigDict, Field

from ..exceptions import CniProtocolError
from .validation import PlainInt

# Keep Annotated as a runtime alias for PDC Struct field introspection.
T = TypeVar("T")
UInt8Field = Annotated[T, Field(json_schema_extra={"struct_format": "B"})]
# Use plain int: PDC Struct's UInt8 subclass is also returned by its unpack handler.
UInt8 = Annotated[UInt8Field[PlainInt], Field(ge=0, le=255)]


class TypedBytes(StructModel):
    """Validated fixed-width binary model, serialized with bytes(model)."""

    model_config = ConfigDict(
        frozen=True, strict=True, extra="forbid", validate_default=True
    )
    struct_config: ClassVar[StructConfig] = StructConfig(
        mode=StructMode.C_COMPATIBLE,
        byte_order=ByteOrder.BIG_ENDIAN,
    )

    @classmethod
    def byte_size(cls) -> int:
        return cls.struct_size()

    def __bytes__(self) -> bytes:
        return self.to_bytes()

    @classmethod
    def decode(cls, raw: bytes) -> Self:
        """Parse exactly one complete model; normalize wire errors."""
        if not isinstance(raw, bytes):
            raise TypeError("raw must be bytes")
        try:
            return cls.from_bytes(raw)
        except (StructUnpackError, ValueError) as exc:
            raise CniProtocolError(f"Invalid {cls.__name__}: {exc}") from exc
