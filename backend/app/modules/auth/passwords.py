"""Password and setup-code hashing with argon2 (FR-AUTH-6).

argon2 is deliberately CPU-heavy, so every hash/verify runs in a worker thread, never on the
event loop (NFR-B1). The credential scheme is isolated here so Q1 can change (FR-AUTH-8).
"""

import asyncio
from typing import Any

import argon2
from argon2.exceptions import InvalidHashError, VerificationError

MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128


class PasswordHasher:
    def __init__(self, **argon2_params: Any) -> None:
        """argon2_params override the library defaults; tests pass cheap ones."""
        self._hasher = argon2.PasswordHasher(**argon2_params)
        self._dummy_hash: str | None = None

    async def hash(self, secret: str) -> str:
        return await asyncio.to_thread(self._hasher.hash, secret)

    async def verify(self, hashed: str | None, secret: str) -> bool:
        """False for a wrong secret or a missing hash. A missing hash still costs one full
        verification, so response timing does not reveal whether an account exists."""
        if hashed is None:
            await asyncio.to_thread(self._verify, await self._dummy(), secret)
            return False
        return await asyncio.to_thread(self._verify, hashed, secret)

    def needs_rehash(self, hashed: str) -> bool:
        return self._hasher.check_needs_rehash(hashed)

    def _verify(self, hashed: str, secret: str) -> bool:
        try:
            return self._hasher.verify(hashed, secret)
        except (VerificationError, InvalidHashError):
            return False

    async def _dummy(self) -> str:
        if self._dummy_hash is None:
            self._dummy_hash = await self.hash("not-a-real-password")
        return self._dummy_hash
