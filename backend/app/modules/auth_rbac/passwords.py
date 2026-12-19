"""Password rules and hashing. Uses stdlib scrypt: no extra dependency."""

import base64
import hashlib
import hmac
import os
import re

MIN_LENGTH = 12
MAX_LENGTH = 128
USERNAME_RE = re.compile(r"^[a-z0-9._-]{3,64}$")

_N, _R, _P = 2**14, 8, 1


def normalize_username(value: str) -> str:
    return value.strip().lower()


def password_problem(password: str, username: str | None = None) -> str | None:
    """Return why a password is not allowed, or None when it is fine."""
    if len(password) < MIN_LENGTH:
        return f"Password must be at least {MIN_LENGTH} characters"
    if len(password) > MAX_LENGTH:
        return f"Password must be at most {MAX_LENGTH} characters"
    if username and password.lower() == username.lower():
        return "Password must not be the same as the username"
    return None


def _derive(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(
        password.encode(), salt=salt, n=n, r=r, p=p, maxmem=64 * 1024 * 1024
    )


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = _derive(password, salt, _N, _R, _P)
    b64 = lambda b: base64.b64encode(b).decode()  # noqa: E731
    return f"scrypt${_N}${_R}${_P}${b64(salt)}${b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, digest = stored.split("$")
        expected = base64.b64decode(digest)
        actual = _derive(password, base64.b64decode(salt), int(n), int(r), int(p))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


# Verified against when the username is unknown, so timing does not reveal it.
DUMMY_HASH = hash_password("not-a-real-password")
