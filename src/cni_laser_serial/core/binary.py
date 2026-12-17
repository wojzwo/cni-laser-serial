"""Shared validated, fixed-width binary models."""

from abc import ABC, abstractmethod
from struct import Struct
from struct import error as StructError
from typing import Annotated, ClassVar, Self

from pydantic import BaseModel, ConfigDict, Field

from ..exceptions import CniProtocolError
from .validation import PlainInt

UInt8 = Annotated[PlainInt, Field(ge=0, le=255)]


class TypedBytes(BaseModel, ABC):
    """Validated binary model with an explicit standard-library struct layout."""

    model_config = ConfigDict(
        frozen=True, strict=True, extra="forbid", validate_default=True
    )
    _layout: ClassVar[Struct]

    @classmethod
    def byte_size(cls) -> int:
        return cls._layout.size

    @abstractmethod
    def __bytes__(self) -> bytes:
        """Serialize the validated model in wire order."""

    @classmethod
    @abstractmethod
    def _decode(cls, raw: bytes) -> Self:
        """Unpack wire values and construct a validated model."""

    @classmethod
    def decode(cls, raw: bytes) -> Self:
        """Parse exactly one complete model; normalize wire errors."""
        if not isinstance(raw, bytes):
            raise TypeError("raw must be bytes")
        if len(raw) != cls.byte_size():
            raise CniProtocolError(
                f"Invalid {cls.__name__} size: {len(raw)}; expected {cls.byte_size()}"
            )
        try:
            return cls._decode(raw)
        except CniProtocolError:
            raise
        except (StructError, ValueError) as exc:
            raise CniProtocolError(f"Invalid {cls.__name__}: {exc}") from exc
