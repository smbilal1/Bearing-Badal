"""Opaque tokens and one-time setup codes.

Access and refresh tokens are random strings stored only as HMAC-SHA256(pepper, token): a
fast, deterministic hash that can be looked up by value. A database leak alone does not reveal
usable tokens. Setup codes are typed by people, so they use argon2 like passwords instead.
"""

import hashlib
import hmac
import secrets

# No 0/O, 1/I/L: easy to read out over the phone.
SETUP_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
SETUP_CODE_LENGTH = 12


class TokenHasher:
    def __init__(self, pepper: str) -> None:
        self._key = pepper.encode()

    def hash(self, token: str) -> str:
        return hmac.new(self._key, token.encode(), hashlib.sha256).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


def new_setup_code() -> str:
    """e.g. "K7QM-3XPA-W9TD"."""
    raw = "".join(secrets.choice(SETUP_CODE_ALPHABET) for _ in range(SETUP_CODE_LENGTH))
    return "-".join(raw[i : i + 4] for i in range(0, SETUP_CODE_LENGTH, 4))


def normalize_setup_code(code: str) -> str:
    """Accept any case and any separators: "k7qm 3xpa-w9td" == "K7QM-3XPA-W9TD"."""
    return "".join(ch for ch in code.upper() if ch.isalnum())
