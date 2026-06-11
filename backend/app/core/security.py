"""JWT y passwords compatibles bit a bit con el backend Laravel.

El token usa HS256 con los mismos claims (`user_id`, `usuario`, `categoria_id`,
`iat`, `exp`) y el mismo secreto, de modo que tokens emitidos por Laravel validan
aquí y viceversa durante el cutover.
"""

import base64
import hashlib
import hmac
import json
import time
from typing import Any

import bcrypt

from app.core.config import get_settings

_JWT_HEADER = {"typ": "JWT", "alg": "HS256"}


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64url_decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _sign(message: bytes) -> bytes:
    secret = get_settings().jwt_secret.encode()
    return hmac.new(secret, message, hashlib.sha256).digest()


def create_jwt(user_id: int, usuario: str, categoria_id: int) -> str:
    now = int(time.time())
    payload: dict[str, Any] = {
        "user_id": user_id,
        "usuario": usuario,
        "categoria_id": categoria_id,
        "iat": now,
        "exp": now + get_settings().jwt_ttl_hours * 3600,
    }
    header_b64 = _b64url_encode(json.dumps(_JWT_HEADER, separators=(",", ":")).encode())
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{header_b64}.{payload_b64}".encode()
    signature_b64 = _b64url_encode(_sign(signing_input))
    return f"{header_b64}.{payload_b64}.{signature_b64}"


def decode_jwt(token: str) -> dict[str, Any] | None:
    parts = token.split(".")
    if len(parts) != 3:
        return None
    header_b64, payload_b64, signature_b64 = parts
    expected = _sign(f"{header_b64}.{payload_b64}".encode())
    try:
        received = _b64url_decode(signature_b64)
    except Exception:
        return None
    if not hmac.compare_digest(expected, received):
        return None
    try:
        payload: dict[str, Any] = json.loads(_b64url_decode(payload_b64))
    except Exception:
        return None
    if payload.get("exp", 0) < time.time():
        return None
    return payload


def token_blacklist_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, stored_hash: str) -> bool:
    """bcrypt con fallback MD5 del sistema PHP original."""
    if stored_hash.startswith(("$2y$", "$2a$", "$2b$")):
        candidate = stored_hash.replace("$2y$", "$2b$", 1).encode()
        try:
            return bcrypt.checkpw(plain.encode(), candidate)
        except ValueError:
            return False
    return hmac.compare_digest(hashlib.md5(plain.encode()).hexdigest(), stored_hash)


def is_legacy_hash(stored_hash: str) -> bool:
    return not stored_hash.startswith(("$2y$", "$2a$", "$2b$"))
