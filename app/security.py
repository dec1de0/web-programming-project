"""Password hashing and strictly validated, short-lived access tokens."""

import os
from datetime import datetime, timedelta, timezone
from uuid import UUID
import jwt
from pwdlib import PasswordHash
from fastapi import HTTPException

password_hasher = PasswordHash.recommended()
DUMMY_HASH = password_hasher.hash("dummy-password-for-missing-users")
TOKEN_SECONDS = 1800
ISSUER = "bitrate"
AUDIENCE = "bitrate-api"


def jwt_secret():
    secret = os.getenv("JWT_SECRET_KEY", "")
    if len(secret.encode()) < 32:
        raise RuntimeError("Set JWT_SECRET_KEY to a random secret of at least 32 bytes")
    return secret


def unauthorized():
    return HTTPException(
        status_code=401,
        detail="Invalid credentials or access token",
        headers={"WWW-Authenticate": "Bearer"},
    )


def create_token(user_id: UUID, secret: str):
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user_id),
            "iat": now,
            "exp": now + timedelta(seconds=TOKEN_SECONDS),
            "iss": ISSUER,
            "aud": AUDIENCE,
            "type": "access",
        },
        secret,
        algorithm="HS256",
    )


def token_user_id(token: str, secret: str):
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={"require": ["sub", "iat", "exp", "iss", "aud", "type"]},
        )
        if payload["type"] != "access":
            raise ValueError("Wrong token type")
        return UUID(payload["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError):
        raise unauthorized() from None
