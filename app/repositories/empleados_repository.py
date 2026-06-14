from collections.abc import Sequence
from datetime import timedelta
from typing import Any

from sqlalchemy import Row, case, desc, distinct, func, literal_column, select, union, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.timeutils import now_mx
from app.models import BiometricCredential, Categoria, LogActividad, LoginLog, Usuario
from app.models.usuarios import SesionEmpleado


class EmpleadosRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_activos(self) -> Sequence[Row[Any]]:
        stmt = (
            select(
                Usuario.id,
                Usuario.usuario,
                Usuario.nombre,
                Usuario.email,
                Usuario.telefono,
                Usuario.categoria_id,
                func.coalesce(Categoria.nombre, "Sin categoría").label("categoria_nombre"),
                Usuario.estado,
                Usuario.foto,
                Usuario.ultimo_login,
            )
            .join(Categoria, Usuario.categoria_id == Categoria.id, isouter=True)
            .where(Usuario.estado == "activo")
            .order_by(Usuario.nombre)
        )
        result = await self._session.execute(stmt)
        return result.all()

    async def login_stats(self) -> dict[int, tuple[int, int]]:
        stmt = select(
            LoginLog.usuario_id,
            func.sum(case((LoginLog.estado == "success", 1), else_=0)).label("total_logins"),
            func.sum(case((LoginLog.estado == "failed", 1), else_=0)).label("intentos_fallidos"),
        ).group_by(LoginLog.usuario_id)
        result = await self._session.execute(stmt)
        return {
            row.usuario_id: (int(row.total_logins or 0), int(row.intentos_fallidos or 0))
            for row in result.all()
            if row.usuario_id is not None
        }

    async def sesiones_activas_ids(self) -> set[int]:
        umbral = now_mx() - timedelta(minutes=10)
        stmt = select(SesionEmpleado.usuario_id).where(
            SesionEmpleado.estado == "abierta",
            SesionEmpleado.ultimo_latido >= umbral,
        )
        rows = (await self._session.execute(stmt)).all()
        return {row[0] for row in rows}

    async def usuarios_con_huella(self) -> set[int]:
        result = await self._session.scalars(select(distinct(BiometricCredential.usuario_id)))
        return set(result.all())

    async def logs_recientes(self, limit: int = 100) -> Sequence[Row[Any]]:
        login_logs = select(
            LoginLog.id,
            LoginLog.fecha,
            LoginLog.ip,
            LoginLog.estado,
            Usuario.usuario,
            Usuario.nombre,
            Usuario.categoria_id,
        ).join(Usuario, LoginLog.usuario_id == Usuario.id)
        actividad_logs = select(
            LogActividad.id,
            LogActividad.fecha,
            LogActividad.ip,
            LogActividad.accion.label("estado"),
            Usuario.usuario,
            Usuario.nombre,
            Usuario.categoria_id,
        ).join(Usuario, LogActividad.user_id == Usuario.id)
        stmt = union(login_logs, actividad_logs).order_by(desc(literal_column("fecha"))).limit(limit)
        result = await self._session.execute(stmt)
        return result.all()

    async def categorias_por_id(self) -> dict[int, str]:
        result = await self._session.execute(select(Categoria.id, Categoria.nombre))
        return {row.id: row.nombre for row in result.all()}

    async def usuario_existe(self, usuario: str, excepto_id: int | None = None) -> bool:
        stmt = select(Usuario.id).where(Usuario.usuario == usuario)
        if excepto_id is not None:
            stmt = stmt.where(Usuario.id != excepto_id)
        return await self._session.scalar(stmt) is not None

    async def categoria_existe(self, categoria_id: int) -> bool:
        return await self._session.scalar(
            select(Categoria.id).where(Categoria.id == categoria_id)
        ) is not None

    async def create(self, valores: dict[str, Any]) -> int:
        usuario = Usuario(**valores)
        self._session.add(usuario)
        await self._session.flush()
        return usuario.id

    async def update(self, usuario_id: int, valores: dict[str, Any]) -> None:
        await self._session.execute(
            update(Usuario).where(Usuario.id == usuario_id).values(**valores)
        )

    async def log_actividad(self, user_id: int, accion: str, ip: str | None, detalles: str) -> None:
        self._session.add(
            LogActividad(user_id=user_id, accion=accion, ip=ip, detalles=detalles, fecha=now_mx())
        )

    async def commit(self) -> None:
        await self._session.commit()
