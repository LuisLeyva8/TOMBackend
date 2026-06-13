from collections.abc import Sequence
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.floor_plan import FloorPlanObject, RestaurantZone
from app.models.mesas import Mesa


class FloorPlanRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ── Zones ─────────────────────────────────────────────────────────────

    async def list_zones(self) -> Sequence[RestaurantZone]:
        stmt = select(RestaurantZone).order_by(RestaurantZone.orden, RestaurantZone.id)
        return (await self._session.execute(stmt)).scalars().all()

    async def get_zone(self, zone_id: int) -> RestaurantZone | None:
        return await self._session.get(RestaurantZone, zone_id)

    async def create_zone(self, nombre: str, orden: int = 0) -> RestaurantZone:
        zone = RestaurantZone(nombre=nombre, orden=orden)
        self._session.add(zone)
        await self._session.flush()
        return zone

    async def update_zone(self, zone_id: int, values: dict[str, Any]) -> None:
        await self._session.execute(
            update(RestaurantZone).where(RestaurantZone.id == zone_id).values(**values)
        )

    async def delete_zone(self, zone_id: int) -> None:
        await self._session.execute(
            delete(RestaurantZone).where(RestaurantZone.id == zone_id)
        )

    async def count_zones(self) -> int:
        from sqlalchemy import func
        result = await self._session.scalar(select(func.count()).select_from(RestaurantZone))
        return result or 0

    # ── Objects ───────────────────────────────────────────────────────────

    async def list_objects_by_zone(self, zone_id: int) -> Sequence[FloorPlanObject]:
        stmt = (
            select(FloorPlanObject)
            .where(FloorPlanObject.zone_id == zone_id)
            .order_by(FloorPlanObject.z_index, FloorPlanObject.id)
        )
        return (await self._session.execute(stmt)).scalars().all()

    async def list_all_objects(self) -> Sequence[FloorPlanObject]:
        stmt = select(FloorPlanObject).order_by(FloorPlanObject.zone_id, FloorPlanObject.z_index)
        return (await self._session.execute(stmt)).scalars().all()

    async def get_object(self, obj_id: int) -> FloorPlanObject | None:
        return await self._session.get(FloorPlanObject, obj_id)

    async def create_object(self, data: dict[str, Any]) -> FloorPlanObject:
        obj = FloorPlanObject(**data)
        self._session.add(obj)
        await self._session.flush()
        return obj

    async def update_object(self, obj_id: int, values: dict[str, Any]) -> None:
        await self._session.execute(
            update(FloorPlanObject)
            .where(FloorPlanObject.id == obj_id)
            .values(**values)
        )

    async def delete_object(self, obj_id: int) -> None:
        await self._session.execute(
            delete(FloorPlanObject).where(FloorPlanObject.id == obj_id)
        )

    async def batch_update_positions(
        self, items: list[dict[str, Any]]
    ) -> None:
        for item in items:
            vals: dict[str, Any] = {
                "pos_x": item["pos_x"],
                "pos_y": item["pos_y"],
            }
            if "rotation" in item and item["rotation"] is not None:
                vals["rotation"] = item["rotation"]
            await self._session.execute(
                update(FloorPlanObject)
                .where(FloorPlanObject.id == item["id"])
                .values(**vals)
            )

    async def mesa_already_placed(self, mesa_id: int, exclude_object_id: int | None = None) -> bool:
        stmt = select(FloorPlanObject.id).where(FloorPlanObject.mesa_id == mesa_id)
        if exclude_object_id is not None:
            stmt = stmt.where(FloorPlanObject.id != exclude_object_id)
        result = await self._session.scalar(stmt)
        return result is not None

    # ── Mesas helpers ─────────────────────────────────────────────────────

    async def get_mesa(self, mesa_id: int) -> Mesa | None:
        return await self._session.get(Mesa, mesa_id)

    async def get_mesas_by_ids(self, mesa_ids: list[int]) -> Sequence[Mesa]:
        if not mesa_ids:
            return []
        stmt = select(Mesa).where(Mesa.id.in_(mesa_ids))
        return (await self._session.execute(stmt)).scalars().all()

    async def list_all_mesas(self) -> Sequence[Mesa]:
        return (await self._session.execute(select(Mesa).order_by(Mesa.numero))).scalars().all()

    async def get_next_mesa_numero(self) -> int:
        from sqlalchemy import func
        max_num = await self._session.scalar(select(func.max(Mesa.numero)))
        return (max_num or 0) + 1

    async def create_mesa(self, numero: int, capacidad: int = 4) -> Mesa:
        mesa = Mesa(numero=numero, capacidad=capacidad, estado="libre")
        self._session.add(mesa)
        await self._session.flush()
        return mesa

    # ── Commit ────────────────────────────────────────────────────────────

    async def commit(self) -> None:
        await self._session.commit()
