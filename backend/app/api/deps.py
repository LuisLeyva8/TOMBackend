from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_jwt, token_blacklist_hash
from app.domain.exceptions import ForbiddenError, UnauthorizedError
from app.domain.roles import Rol
from app.infrastructure.database import get_db
from app.models import JwtBlacklist, Usuario

DbSession = Annotated[AsyncSession, Depends(get_db)]


def extract_token(request: Request) -> str | None:
    query_token = request.query_params.get("token")
    if query_token:
        return query_token
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header.removeprefix("Bearer ").strip()
    return request.headers.get("Api-Token")


async def get_current_user(request: Request, session: DbSession) -> Usuario:
    token = extract_token(request)
    if not token:
        raise UnauthorizedError("Token no proporcionado")

    payload = decode_jwt(token)
    if payload is None:
        raise UnauthorizedError("Token inválido o expirado")

    blacklisted = await session.scalar(
        select(JwtBlacklist.id).where(JwtBlacklist.token == token_blacklist_hash(token))
    )
    if blacklisted is not None:
        raise UnauthorizedError("Token inválido o expirado")

    user = await session.get(Usuario, payload["user_id"])
    if user is None:
        raise UnauthorizedError("Usuario no encontrado")
    return user


CurrentUser = Annotated[Usuario, Depends(get_current_user)]


def require_roles(*roles: Rol) -> Callable[..., Awaitable[Usuario]]:
    async def checker(user: CurrentUser, session: DbSession) -> Usuario:
        estado_actual = await session.scalar(
            select(Usuario.categoria_id).where(Usuario.id == user.id, Usuario.estado == "activo")
        )
        if estado_actual is None:
            raise ForbiddenError("Usuario inactivo o no encontrado")
        if estado_actual not in [int(r) for r in roles]:
            raise ForbiddenError("No tienes permiso para esta acción")
        return user

    return checker
