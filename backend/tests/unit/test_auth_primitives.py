from datetime import UTC, datetime, timedelta

import pytest

from app.modules.auth.tokens import (
    SETUP_CODE_ALPHABET,
    TokenHasher,
    new_setup_code,
    new_token,
    normalize_setup_code,
)
from app.modules.rate_limit.service import RateLimiter
from tests.fakes import FAST_PASSWORDS, Clock, FakeRateLimitStore


def test_token_hash_is_deterministic_and_depends_on_the_pepper() -> None:
    token = new_token()
    assert TokenHasher("a").hash(token) == TokenHasher("a").hash(token)
    assert TokenHasher("a").hash(token) != TokenHasher("b").hash(token)
    assert token not in TokenHasher("a").hash(token)


def test_setup_code_format() -> None:
    code = new_setup_code()
    groups = code.split("-")
    assert [len(g) for g in groups] == [4, 4, 4]
    assert set("".join(groups)) <= set(SETUP_CODE_ALPHABET)
    assert normalize_setup_code(code.lower().replace("-", " ")) == code.replace("-", "")


async def test_password_hasher_round_trip() -> None:
    hashed = await FAST_PASSWORDS.hash("secret value 1")
    assert await FAST_PASSWORDS.verify(hashed, "secret value 1")
    assert not await FAST_PASSWORDS.verify(hashed, "secret value 2")
    assert not await FAST_PASSWORDS.verify(None, "anything")
    assert not await FAST_PASSWORDS.verify("not-a-hash", "anything")


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (datetime(2026, 10, 1, 9, 7, 30, tzinfo=UTC), datetime(2026, 10, 1, 9, 0, tzinfo=UTC)),
        (datetime(2026, 10, 1, 9, 15, 0, tzinfo=UTC), datetime(2026, 10, 1, 9, 15, tzinfo=UTC)),
    ],
)
def test_window_start_is_aligned(now: datetime, expected: datetime) -> None:
    limiter = RateLimiter(FakeRateLimitStore(), clock=lambda: now)
    assert limiter.window_start(timedelta(minutes=15)) == expected


async def test_counts_reset_in_a_new_window() -> None:
    clock = Clock(datetime(2026, 10, 1, 9, 0, tzinfo=UTC))
    limiter = RateLimiter(FakeRateLimitStore(), clock=clock)
    window = timedelta(minutes=15)
    assert await limiter.hit("k", window) == 1
    assert await limiter.hit("k", window) == 2
    assert await limiter.is_exceeded("k", 2, window)
    clock.advance(minutes=15)
    assert await limiter.count("k", window) == 0
