from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.timeutils import now_mx
from app.models import JwtBlacklist, LoginLog, Usuario
from app.models.usuarios import SesionEmpleado


class AuthRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_usuario(self, usuario: str) -> Usuario | None:
        return await self._session.scalar(select(Usuario).where(Usuario.usuario == usuario))

    async def log_login(self, usuario_id: int | None, ip: str | None, user_agent: str | None, estado: str) -> None:
        self._session.add(
            LoginLog(usuario_id=usuario_id, fecha=now_mx(), ip=ip, user_agent=user_agent, estado=estado)
        )

    async def rehash_password(self, usuario_id: int, new_hash: str) -> None:
        await self._session.execute(
            update(Usuario).where(Usuario.id == usuario_id).values(password=new_hash)
        )

    async def blacklist_token(self, token_hash: str, expires_at: datetime) -> None:
        exists = await self._session.scalar(
            select(JwtBlacklist.id).where(JwtBlacklist.token == token_hash)
        )
        if exists is None:
            self._session.add(
                JwtBlacklist(token=token_hash, expires_at=expires_at, created_at=now_mx())
            )

    async def abrir_sesion(self, usuario_id: int) -> None:
        # Close any existing open session first
        await self._session.execute(
            update(SesionEmpleado)
            .where(SesionEmpleado.usuario_id == usuario_id, SesionEmpleado.estado == "abierta")
            .values(estado="cerrada", fin=now_mx())
            .execution_options(synchronize_session=False)
        )
        self._session.add(
            SesionEmpleado(usuario_id=usuario_id, inicio=now_mx(), ultimo_latido=now_mx())
        )

    async def cerrar_sesion_activa(self, usuario_id: int) -> None:
        await self._session.execute(
            update(SesionEmpleado)
            .where(SesionEmpleado.usuario_id == usuario_id, SesionEmpleado.estado == "abierta")
            .values(estado="cerrada", fin=now_mx())
            .execution_options(synchronize_session=False)
        )

    async def actualizar_latido(self, usuario_id: int) -> None:
        await self._session.execute(
            update(SesionEmpleado)
            .where(SesionEmpleado.usuario_id == usuario_id, SesionEmpleado.estado == "abierta")
            .values(ultimo_latido=now_mx())
            .execution_options(synchronize_session=False)
        )

    async def commit(self) -> None:
        await self._session.commit()
