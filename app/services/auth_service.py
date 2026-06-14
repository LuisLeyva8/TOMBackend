import base64
import json
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    create_jwt,
    hash_password,
    is_legacy_hash,
    token_blacklist_hash,
    verify_password,
)
from app.domain.exceptions import UnauthorizedError
from app.models import Usuario
from app.repositories.auth_repository import AuthRepository


def public_url(base_url: str, path: str | None) -> str | None:
    if not path:
        return None
    if path.startswith(("http://", "https://", "data:")):
        return path
    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = AuthRepository(session)

    async def login(
        self, usuario: str, password: str, ip: str | None, user_agent: str | None, base_url: str
    ) -> dict[str, Any]:
        user = await self._repo.get_by_usuario(usuario)

        if user is None or not verify_password(password, user.password):
            await self._repo.log_login(user.id if user else None, ip, user_agent, "failed")
            await self._repo.commit()
            raise UnauthorizedError(
                "Credenciales incorrectas",
                body={"success": False, "message": "Credenciales incorrectas"},
            )

        if is_legacy_hash(user.password):
            await self._repo.rehash_password(user.id, hash_password(password))

        token = create_jwt(user.id, user.usuario, user.categoria_id or 2)
        await self._repo.log_login(user.id, ip, user_agent, "success")
        await self._repo.abrir_sesion(user.id)
        await self._repo.commit()

        return {
            "success": True,
            "token": token,
            "usuario": user.usuario,
            "categoria_id": int(user.categoria_id or 2),
            "user": {
                "id": user.id,
                "nombre": user.nombre,
                "rol": user.categoria_id or 2,
                "usuario": user.usuario,
                "foto_perfil": public_url(base_url, user.foto_perfil or user.foto),
            },
        }

    def refresh(self, user: Usuario) -> dict[str, Any]:
        return {
            "success": True,
            "token": create_jwt(user.id, user.usuario, user.categoria_id or 2),
        }

    async def logout(self, auth_header: str) -> dict[str, Any]:
        if auth_header.startswith("Bearer "):
            token = auth_header.removeprefix("Bearer ")
            parts = token.split(".")
            if len(parts) == 3:
                try:
                    payload = json.loads(
                        base64.urlsafe_b64decode(parts[1] + "=" * (-len(parts[1]) % 4))
                    )
                    expires_at = datetime.fromtimestamp(payload.get("exp", 0))
                    uid = payload.get("user_id")
                    await self._repo.blacklist_token(token_blacklist_hash(token), expires_at)
                    if uid:
                        await self._repo.cerrar_sesion_activa(int(uid))
                    await self._repo.commit()
                except Exception:
                    pass
        return {"success": True, "message": "Sesión cerrada correctamente"}

    async def heartbeat(self, user_id: int) -> dict[str, Any]:
        await self._repo.actualizar_latido(user_id)
        await self._repo.commit()
        return {"ok": True}
