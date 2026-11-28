"""Typed logical field identity independent of wire encoding."""

from dataclasses import dataclass
from typing import TYPE_CHECKING


@dataclass(frozen=True, slots=True, eq=False)
class Field[T]:
    """Typed domain field identity, independent of its wire representation."""

    name: str

    if TYPE_CHECKING:

        def _type_invariant(self, value: T) -> T:
            # Preserve the invariant field/value binding for static type checking.
            return value
