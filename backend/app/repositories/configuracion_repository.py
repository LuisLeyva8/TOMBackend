from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.order_status import OrderStatus
from app.models import Mesa, Negocio, Orden, Usuario


class ConfiguracionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def first_negocio(self) -> Negocio | None:
        return await self._session.scalar(select(Negocio).order_by(Negocio.id).limit(1))

    def add_negocio(self, negocio: Negocio) -> None:
        self._session.add(negocio)

    async def count_ordenes_activas(self) -> int:
        return (
            await self._session.scalar(
                select(func.count()).select_from(Orden).where(
                    Orden.estado.in_(OrderStatus.active_statuses())
                )
            )
        ) or 0

    async def cancelar_ordenes_activas(self) -> None:
        await self._session.execute(
            update(Orden)
            .where(Orden.estado.in_(OrderStatus.active_statuses()))
            .values(estado="cancelada")
        )

    async def reset_mesas(self) -> None:
        await self._session.execute(
            update(Mesa)
            .where(Mesa.estado != "reservada")
            .values(estado="libre", mesero_id=None, mesa_padre_id=None)
        )
        await self._session.execute(
            update(Mesa)
            .where(Mesa.estado == "reservada")
            .values(mesero_id=None, mesa_padre_id=None)
        )

    async def get_usuario(self, usuario_id: int) -> Usuario | None:
        return await self._session.get(Usuario, usuario_id)

    async def update_usuario(self, usuario_id: int, valores: dict[str, Any]) -> None:
        await self._session.execute(
            update(Usuario).where(Usuario.id == usuario_id).values(**valores)
        )

    async def commit(self) -> None:
        await self._session.commit()
