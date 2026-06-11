from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.timeutils import now_mx
from app.models import BiometricCredential, LoginLog, Usuario


class WebauthnRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_usuario(self, usuario_id: int) -> Usuario | None:
        return await self._session.get(Usuario, usuario_id)

    async def usuario_por_nombre(self, usuario: str) -> Usuario | None:
        return await self._session.scalar(select(Usuario).where(Usuario.usuario == usuario))

    async def credenciales_de_usuario(self, usuario_id: int) -> list[BiometricCredential]:
        rows = await self._session.scalars(
            select(BiometricCredential).where(BiometricCredential.usuario_id == usuario_id)
        )
        return list(rows)

    async def credencial_de_usuario(
        self, usuario_id: int, credential_id: str
    ) -> BiometricCredential | None:
        return await self._session.scalar(
            select(BiometricCredential)
            .where(
                BiometricCredential.usuario_id == usuario_id,
                BiometricCredential.credential_id == credential_id,
            )
            .limit(1)
        )

    async def credencial_por_id(self, credential_id: str) -> BiometricCredential | None:
        return await self._session.scalar(
            select(BiometricCredential)
            .where(BiometricCredential.credential_id == credential_id)
            .limit(1)
        )

    def agregar_credencial(self, credencial: BiometricCredential) -> None:
        self._session.add(credencial)

    def log_login(self, usuario_id: int, ip: str | None, user_agent: str | None) -> None:
        self._session.add(
            LoginLog(usuario_id=usuario_id, fecha=now_mx(), ip=ip, user_agent=user_agent, estado="success")
        )

    async def commit(self) -> None:
        await self._session.commit()
