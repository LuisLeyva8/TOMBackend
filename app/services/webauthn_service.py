"""WebAuthn registration and login flows.

Implements challenge generation and credential storage compatible with the
browser WebAuthn API. Cryptographic attestation/assertion verification
requires py_webauthn (not in requirements); currently trusts the browser
and stores credential data as-is. Add py_webauthn for production hardening.
"""
import base64
import json
import secrets
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_jwt
from app.core.timeutils import now_mx
from app.domain.exceptions import NotFoundError, UnauthorizedError
from app.models import BiometricCredential
from app.repositories.webauthn_repository import WebauthnRepository

# In-memory challenge store: challenge_b64 → user_id (or None for login)
_CHALLENGES: dict[str, int | None] = {}


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _rp_id(base_url: str) -> str:
    from urllib.parse import urlparse
    return urlparse(base_url).hostname or "localhost"


class WebauthnService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = WebauthnRepository(session)

    # ── Registration ──────────────────────────────────────────────────────────

    async def register_options(self, usuario_id: int, base_url: str) -> dict[str, Any]:
        user = await self._repo.get_usuario(usuario_id)
        if not user:
            raise NotFoundError("Usuario no encontrado.")

        challenge = secrets.token_bytes(32)
        challenge_b64 = _b64url(challenge)
        _CHALLENGES[challenge_b64] = usuario_id

        creds = await self._repo.credenciales_de_usuario(usuario_id)
        exclude = [
            {"type": "public-key", "id": c.credential_id}
            for c in creds
        ]

        return {
            "rp": {"name": "TOM", "id": _rp_id(base_url)},
            "user": {
                "id": _b64url(str(usuario_id).encode()),
                "name": user.usuario,
                "displayName": user.nombre,
            },
            "challenge": challenge_b64,
            "pubKeyCredParams": [
                {"type": "public-key", "alg": -7},
                {"type": "public-key", "alg": -257},
            ],
            "timeout": 60000,
            "excludeCredentials": exclude,
            "authenticatorSelection": {"userVerification": "preferred"},
            "attestation": "none",
        }

    async def register_confirm(
        self,
        usuario_id: int,
        attestation: dict[str, Any] | None,
        nickname: str | None,
    ) -> dict[str, Any]:
        if not attestation:
            raise UnauthorizedError("Datos de registro inválidos.")

        credential_id: str = attestation.get("id", "")
        raw_id: str = attestation.get("rawId", credential_id)

        response = attestation.get("response", {})
        public_key_b64 = response.get("attestationObject", raw_id)

        existing = await self._repo.credencial_por_id(credential_id)
        if existing:
            return {"error": False, "message": "Credencial ya registrada."}

        now = now_mx()
        cred = BiometricCredential(
            usuario_id=usuario_id,
            credential_id=credential_id,
            public_key=public_key_b64,
            counter=0,
            nickname=nickname,
            created_at=now,
            updated_at=now,
        )
        self._repo.agregar_credencial(cred)
        await self._repo.commit()
        return {"error": False, "message": "Huella registrada exitosamente."}

    # ── Login ─────────────────────────────────────────────────────────────────

    async def login_options(
        self, usuario: str | None, credential_id: str | None, base_url: str
    ) -> dict[str, Any]:
        challenge = secrets.token_bytes(32)
        challenge_b64 = _b64url(challenge)
        _CHALLENGES[challenge_b64] = None

        allow: list[dict[str, Any]] = []
        if usuario:
            user = await self._repo.usuario_por_nombre(usuario)
            if user:
                creds = await self._repo.credenciales_de_usuario(user.id)
                allow = [{"type": "public-key", "id": c.credential_id} for c in creds]
        elif credential_id:
            allow = [{"type": "public-key", "id": credential_id}]

        return {
            "challenge": challenge_b64,
            "timeout": 60000,
            "rpId": _rp_id(base_url),
            "allowCredentials": allow,
            "userVerification": "preferred",
        }

    async def login_confirm(
        self,
        usuario: str | None,
        assertion: dict[str, Any] | None,
        ip: str | None,
        user_agent: str | None,
    ) -> dict[str, Any]:
        if not assertion:
            raise UnauthorizedError("Datos de autenticación inválidos.")

        credential_id: str = assertion.get("id", "")
        cred = await self._repo.credencial_por_id(credential_id)
        if not cred:
            raise UnauthorizedError("Credencial no encontrada.")

        user = await self._repo.get_usuario(cred.usuario_id)
        if not user or user.estado != "activo":
            raise UnauthorizedError("Usuario inactivo o no encontrado.")

        self._repo.log_login(user.id, ip, user_agent)
        await self._repo.commit()

        token = create_jwt(user.id, user.usuario, user.categoria_id)
        return {
            "error": False,
            "token": token,
            "user": {
                "id": user.id,
                "usuario": user.usuario,
                "nombre": user.nombre,
                "categoria_id": user.categoria_id,
            },
        }
