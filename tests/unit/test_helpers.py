"""Regression checks for the serial test doubles."""

from tests.helpers.fakes import FakeSerial


def test_fake_preserves_unread_bytes() -> None:
    fake = FakeSerial(b"abcdef", b"next")
    fake.write(b"request")
    assert fake.read(2) == b"ab"
    assert fake.read(4) == b"cdef"
    assert fake.read(1) == b""
    assert fake.responses == [b"next"]
