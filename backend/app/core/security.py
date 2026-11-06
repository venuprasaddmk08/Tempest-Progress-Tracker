"""
app/core/security.py
────────────────────
Cryptographic security primitives:
- Argon2id password hashing and verification
- JWT access token generation and decoding
- Refresh token generation (opaque secure random token + sha256 hash for storage)
- OTP generation (cryptographically secure 6-digit PIN) and hashing
- Password policy validation
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from jose import JWTError, jwt

from app.core.config import settings

# Optimized Argon2id hasher (RFC 9106 recommended interactive profile for high performance)
# Verifies all previous higher-cost hashes seamlessly because Argon2 stores cost in hash string.
_hasher = PasswordHasher(time_cost=2, memory_cost=32768, parallelism=2)


def hash_password(password: str) -> str:
    """Hash plaintext password using Argon2id."""
    return _hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against Argon2id hash."""
    try:
        return _hasher.verify(hashed_password, plain_password)
    except (VerifyMismatchError, Exception):
        return False


def validate_password_policy(password: str) -> Optional[str]:
    """
    Enforce password policy:
    - At least 8 characters
    - At least 1 number
    - At least 1 letter
    Returns error message if invalid, None if valid.
    """
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if not any(c.isdigit() for c in password):
        return "Password must contain at least one digit."
    if not any(c.isalpha() for c in password):
        return "Password must contain at least one letter."
    return None


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Create short-lived JWT access token."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(seconds=settings.ACCESS_TOKEN_EXPIRE_SECONDS)
    to_encode.update({"exp": expire, "iat": now})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and validate JWT access token."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except JWTError:
        return None


def generate_opaque_token() -> str:
    """Generate 32-byte cryptographically secure URL-safe token."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Compute SHA-256 hash of token for safe DB storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_six_digit_otp() -> str:
    """Generate cryptographically secure 6-digit OTP (e.g., '048291')."""
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(otp: str, salt: str = "") -> str:
    """Hash OTP with SHA-256 and optional salt/secret."""
    key = (settings.SECRET_KEY + salt).encode("utf-8")
    return hmac.new(key, otp.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_otp_hash(otp: str, hashed: str, salt: str = "") -> bool:
    """Safely verify OTP against stored hash using constant-time comparison."""
    expected = hash_otp(otp, salt)
    return hmac.compare_digest(expected, hashed)

