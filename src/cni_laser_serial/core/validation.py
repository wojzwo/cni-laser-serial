"""Shared strict scalar validation."""

from typing import Annotated

from pydantic import BeforeValidator


def require_plain_int(value: object) -> int:
    """Reject booleans and integer subclasses before Pydantic coercion."""
    if type(value) is not int:
        raise ValueError("Expected a plain integer")
    return value


PlainInt = Annotated[int, BeforeValidator(require_plain_int)]
