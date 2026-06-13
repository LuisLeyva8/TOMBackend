from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.exceptions import BusinessRuleError, DomainError
from app.repositories.floor_plan_repository import FloorPlanRepository
from app.schemas.floor_plan import (
    BatchPositionUpdate,
    ObjectCreate,
    ObjectUpdate,
    ZoneCreate,
    ZoneUpdate,
)


def _err(msg: str) -> BusinessRuleError:
    return BusinessRuleError(msg, body={"error": True, "message": msg})


def _val(campo: str, msg: str) -> DomainError:
    return DomainError(msg, status_code=422, body={"message": msg, "errors": {campo: [msg]}})


def _serialize_zone(z: Any) -> dict[str, Any]:
    return {
        "id": z.id,
        "nombre": z.nombre,
        "orden": z.orden,
        "activa": z.activa,
    }


def _serialize_object(obj: Any, mesa_map: dict[int, Any] | None = None) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": obj.id,
        "zone_id": obj.zone_id,
        "object_type": obj.object_type,
        "label": obj.label,
        "pos_x": obj.pos_x,
        "pos_y": obj.pos_y,
        "width": obj.width,
        "height": obj.height,
        "rotation": obj.rotation,
        "shape": obj.shape,
        "color": obj.color,
        "font_size": obj.font_size,
        "z_index": obj.z_index,
        "mesa_id": obj.mesa_id,
        "extra_props": obj.extra_props,
    }
    if mesa_map and obj.mesa_id and obj.mesa_id in mesa_map:
        m = mesa_map[obj.mesa_id]
        data["mesa_numero"] = m.numero
        data["mesa_capacidad"] = m.capacidad
        data["mesa_estado"] = m.estado
    else:
        data["mesa_numero"] = None
        data["mesa_capacidad"] = None
        data["mesa_estado"] = None
    return data


class FloorPlanService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = FloorPlanRepository(session)

    # ── Zones ─────────────────────────────────────────────────────────────

    async def list_zones(self) -> dict[str, Any]:
        zones = await self._repo.list_zones()
        return {"error": False, "zones": [_serialize_zone(z) for z in zones]}

    async def create_zone(self, body: ZoneCreate) -> dict[str, Any]:
        if not body.nombre.strip():
            raise _val("nombre", "El nombre de la zona es requerido.")
        zone = await self._repo.create_zone(body.nombre.strip(), body.orden)
        await self._repo.commit()
        return {"error": False, "message": "Zona creada.", "zone": _serialize_zone(zone)}

    async def update_zone(self, zone_id: int, body: ZoneUpdate) -> dict[str, Any]:
        zone = await self._repo.get_zone(zone_id)
        if not zone:
            raise _err("Zona no encontrada.")
        values = {k: v for k, v in body.model_dump().items() if v is not None}
        if values:
            await self._repo.update_zone(zone_id, values)
            await self._repo.commit()
        return {"error": False, "message": "Zona actualizada."}

    async def delete_zone(self, zone_id: int) -> dict[str, Any]:
        zone = await self._repo.get_zone(zone_id)
        if not zone:
            raise _err("Zona no encontrada.")
        if await self._repo.count_zones() <= 1:
            raise _err("Debe existir al menos una zona.")
        await self._repo.delete_zone(zone_id)
        await self._repo.commit()
        return {"error": False, "message": "Zona eliminada."}

    # ── Objects ───────────────────────────────────────────────────────────

    async def list_objects_by_zone(self, zone_id: int) -> dict[str, Any]:
        zone = await self._repo.get_zone(zone_id)
        if not zone:
            raise _err("Zona no encontrada.")
        objects = await self._repo.list_objects_by_zone(zone_id)
        mesa_ids = [o.mesa_id for o in objects if o.mesa_id]
        mesas = await self._repo.get_mesas_by_ids(mesa_ids)
        mesa_map = {m.id: m for m in mesas}
        return {
            "error": False,
            "objects": [_serialize_object(o, mesa_map) for o in objects],
        }

    async def create_object(self, body: ObjectCreate) -> dict[str, Any]:
        zone = await self._repo.get_zone(body.zone_id)
        if not zone:
            raise _val("zone_id", "Zona no encontrada.")

        mesa_id = body.mesa_id
        if body.object_type == "table":
            if mesa_id is not None:
                mesa = await self._repo.get_mesa(mesa_id)
                if not mesa:
                    raise _val("mesa_id", "Mesa no encontrada.")
                if await self._repo.mesa_already_placed(mesa_id):
                    raise _err(f"La mesa #{mesa.numero} ya está en el plano.")
            else:
                # Auto-create a new mesa
                numero = await self._repo.get_next_mesa_numero()
                new_mesa = await self._repo.create_mesa(numero)
                mesa_id = new_mesa.id

        data = body.model_dump()
        data["mesa_id"] = mesa_id
        obj = await self._repo.create_object(data)
        await self._repo.commit()
        # Reload to get full data
        obj = await self._repo.get_object(obj.id)
        mesa_map: dict[int, Any] = {}
        if obj and obj.mesa_id:
            mesa = await self._repo.get_mesa(obj.mesa_id)
            if mesa:
                mesa_map[mesa.id] = mesa
        return {
            "error": False,
            "message": "Objeto creado.",
            "object": _serialize_object(obj, mesa_map),
        }

    async def update_object(self, obj_id: int, body: ObjectUpdate) -> dict[str, Any]:
        obj = await self._repo.get_object(obj_id)
        if not obj:
            raise _err("Objeto no encontrado.")

        values = {k: v for k, v in body.model_dump(exclude_unset=True).items()}

        if "mesa_id" in values and values["mesa_id"] is not None:
            new_mesa_id = values["mesa_id"]
            mesa = await self._repo.get_mesa(new_mesa_id)
            if not mesa:
                raise _val("mesa_id", "Mesa no encontrada.")
            if await self._repo.mesa_already_placed(new_mesa_id, exclude_object_id=obj_id):
                raise _err(f"La mesa #{mesa.numero} ya está en el plano.")

        if values:
            await self._repo.update_object(obj_id, values)
            await self._repo.commit()

        obj = await self._repo.get_object(obj_id)
        mesa_map: dict[int, Any] = {}
        if obj and obj.mesa_id:
            mesa = await self._repo.get_mesa(obj.mesa_id)
            if mesa:
                mesa_map[mesa.id] = mesa
        return {
            "error": False,
            "message": "Objeto actualizado.",
            "object": _serialize_object(obj, mesa_map),
        }

    async def delete_object(self, obj_id: int) -> dict[str, Any]:
        obj = await self._repo.get_object(obj_id)
        if not obj:
            raise _err("Objeto no encontrado.")
        await self._repo.delete_object(obj_id)
        await self._repo.commit()
        return {"error": False, "message": "Objeto eliminado."}

    async def batch_update_positions(self, body: BatchPositionUpdate) -> dict[str, Any]:
        items = [i.model_dump() for i in body.objects]
        await self._repo.batch_update_positions(items)
        await self._repo.commit()
        return {"error": False, "message": "Posiciones actualizadas."}

    # ── View (all zones + objects + mesa states) ──────────────────────────

    async def get_view(self) -> dict[str, Any]:
        zones = await self._repo.list_zones()
        all_objects = await self._repo.list_all_objects()
        all_mesas = await self._repo.list_all_mesas()
        mesa_map = {m.id: m for m in all_mesas}

        objs_by_zone: dict[int, list[Any]] = {}
        for obj in all_objects:
            objs_by_zone.setdefault(obj.zone_id, []).append(obj)

        result = []
        for z in zones:
            zone_objs = objs_by_zone.get(z.id, [])
            result.append({
                **_serialize_zone(z),
                "objects": [_serialize_object(o, mesa_map) for o in zone_objs],
            })

        # Also return flat mesas list for reference
        mesas_list = [
            {
                "id": m.id,
                "numero": m.numero,
                "capacidad": m.capacidad,
                "estado": m.estado,
                "mesero_id": m.mesero_id,
            }
            for m in all_mesas
        ]

        return {"error": False, "zones": result, "mesas": mesas_list}

    async def get_unplaced_mesas(self) -> dict[str, Any]:
        """Return mesas that are not yet placed on any floor plan zone."""
        all_mesas = await self._repo.list_all_mesas()
        all_objects = await self._repo.list_all_objects()
        placed_mesa_ids = {o.mesa_id for o in all_objects if o.mesa_id is not None}
        unplaced = [m for m in all_mesas if m.id not in placed_mesa_ids]
        return {
            "error": False,
            "mesas": [
                {"id": m.id, "numero": m.numero, "capacidad": m.capacidad, "estado": m.estado}
                for m in unplaced
            ],
        }
