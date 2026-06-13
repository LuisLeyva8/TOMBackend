import json
from collections.abc import Sequence
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.timeutils import now_mx
from app.models import GrupoModificador, LogActividad, Modificador, Producto, Promocion


class ModificadoresRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_producto(self, producto_id: int) -> Producto | None:
        return await self._session.get(Producto, producto_id)

    async def get_promocion(self, promocion_id: int) -> Promocion | None:
        return await self._session.get(Promocion, promocion_id)

    async def grupos_de_promocion(self, promocion_id: int, solo_activos: bool = False) -> Sequence[GrupoModificador]:
        stmt = (
            select(GrupoModificador)
            .options(selectinload(GrupoModificador.modificadores))
            .where(GrupoModificador.promocion_id == promocion_id)
            .order_by(GrupoModificador.id)
        )
        if solo_activos:
            stmt = stmt.where(GrupoModificador.activo == 1)
        return (await self._session.execute(stmt)).scalars().all()

    async def grupos_de_producto(self, producto_id: int, solo_activos: bool = False) -> Sequence[GrupoModificador]:
        stmt = (
            select(GrupoModificador)
            .options(selectinload(GrupoModificador.modificadores))
            .where(GrupoModificador.producto_id == producto_id)
            .order_by(GrupoModificador.id)
        )
        if solo_activos:
            stmt = stmt.where(GrupoModificador.activo == 1)
        return (await self._session.execute(stmt)).scalars().all()

    async def grupos_de_productos(self, producto_ids: list[int], solo_activos: bool = True) -> Sequence[GrupoModificador]:
        if not producto_ids:
            return []
        stmt = (
            select(GrupoModificador)
            .options(selectinload(GrupoModificador.modificadores))
            .where(GrupoModificador.producto_id.in_(producto_ids))
            .order_by(GrupoModificador.id)
        )
        if solo_activos:
            stmt = stmt.where(GrupoModificador.activo == 1)
        return (await self._session.execute(stmt)).scalars().all()

    async def get_grupo(self, grupo_id: int) -> GrupoModificador | None:
        return await self._session.get(GrupoModificador, grupo_id)

    async def crear_grupo(
        self,
        producto_id: int | None,
        nombre: str,
        seleccion_multiple: bool,
        promocion_id: int | None = None,
    ) -> GrupoModificador:
        grupo = GrupoModificador(
            producto_id=producto_id,
            promocion_id=promocion_id,
            nombre=nombre,
            seleccion_multiple=seleccion_multiple,
            activo=1,
        )
        self._session.add(grupo)
        await self._session.flush()
        return grupo

    async def actualizar_grupo(self, grupo_id: int, valores: dict[str, Any]) -> None:
        await self._session.execute(
            update(GrupoModificador)
            .where(GrupoModificador.id == grupo_id)
            .values(**valores)
            .execution_options(synchronize_session=False)
        )

    async def eliminar_grupo(self, grupo_id: int) -> None:
        await self._session.execute(
            delete(GrupoModificador)
            .where(GrupoModificador.id == grupo_id)
            .execution_options(synchronize_session=False)
        )

    async def get_modificador(self, modificador_id: int) -> Modificador | None:
        return await self._session.get(Modificador, modificador_id)

    async def crear_modificador(self, grupo_id: int, valores: dict[str, Any]) -> Modificador:
        mod = Modificador(grupo_id=grupo_id, activo=1, **valores)
        self._session.add(mod)
        await self._session.flush()
        return mod

    async def actualizar_modificador(self, modificador_id: int, valores: dict[str, Any]) -> None:
        await self._session.execute(
            update(Modificador)
            .where(Modificador.id == modificador_id)
            .values(**valores)
            .execution_options(synchronize_session=False)
        )

    async def limpiar_otros_defaults(self, grupo_id: int, excepto_id: int) -> None:
        """En grupos de selección única solo puede haber un modificador por defecto."""
        await self._session.execute(
            update(Modificador)
            .where(Modificador.grupo_id == grupo_id, Modificador.id != excepto_id)
            .values(por_defecto=False)
            .execution_options(synchronize_session=False)
        )

    async def eliminar_modificador(self, modificador_id: int) -> None:
        await self._session.execute(
            delete(Modificador)
            .where(Modificador.id == modificador_id)
            .execution_options(synchronize_session=False)
        )

    async def modificadores_activos_de_producto(self, producto_id: int) -> dict[int, Modificador]:
        """Modificadores activos (en grupos activos) del producto, indexados por id."""
        rows = (
            await self._session.execute(
                select(Modificador)
                .join(GrupoModificador, Modificador.grupo_id == GrupoModificador.id)
                .where(
                    GrupoModificador.producto_id == producto_id,
                    GrupoModificador.activo == 1,
                    Modificador.activo == 1,
                )
            )
        ).scalars().all()
        return {m.id: m for m in rows}

    def log_actividad(self, user_id: int, accion: str, detalles: Any, ip: str | None) -> None:
        self._session.add(
            LogActividad(
                user_id=user_id,
                accion=accion,
                detalles=detalles if isinstance(detalles, str) else json.dumps(detalles, separators=(",", ":")),
                ip=ip,
                fecha=now_mx(),
            )
        )

    async def commit(self) -> None:
        await self._session.commit()
