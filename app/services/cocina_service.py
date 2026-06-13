import asyncio
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import manager
from app.core.timeutils import now_mx
from app.domain.exceptions import BusinessRuleError, NotFoundError
from app.models import Usuario
from app.repositories.cocina_repository import CocinaRepository
from app.schemas.cocina import CocinaEstadoRequest, MarcarItemsRequest, RechazarItemRequest, RevertirItemRequest

ESTADOS_COCINA_VALIDOS = {"pendiente", "preparacion", "listo", "cancelada"}


class CocinaService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = CocinaRepository(session)

    async def get_data(self, user: Usuario) -> dict[str, Any]:
        pendientes = await self._repo.contar_por_estado("pendiente")
        preparando = await self._repo.contar_por_estado("preparacion")
        completadas = await self._repo.contar_listas_hoy()

        ordenes_rows = await self._repo.ordenes_en_cocina()
        orden_ids = [r.id for r in ordenes_rows]
        items_rows = await self._repo.items_de_ordenes(orden_ids) if orden_ids else []
        mods_map = await self._repo.modificadores_de_items([r.item_id for r in items_rows])

        items_por_orden: dict[int, list[dict[str, Any]]] = {}
        for item in items_rows:
            items_por_orden.setdefault(item.orden_id, []).append(
                {
                    "item_id": int(item.item_id),
                    "orden_id": int(item.orden_id),
                    "producto_id": int(item.producto_id),
                    "cantidad": int(item.cantidad),
                    "item_estado": item.item_estado,
                    "nombre": item.nombre,
                    "precio": float(item.precio),
                    "notas": item.notas,
                    "modificadores": mods_map.get(item.item_id, []),
                }
            )

        ordenes_pendientes = []
        ordenes_preparando = []
        for r in ordenes_rows:
            ahora = now_mx()
            minutos = int((ahora - r.fecha).total_seconds() // 60) if r.fecha else 0
            entrada: dict[str, Any] = {
                "id": int(r.id),
                "mesa": r.mesa,
                "fecha": r.fecha.strftime("%Y-%m-%d %H:%M:%S") if r.fecha else None,
                "hora_formateada": r.fecha.strftime("%H:%M") if r.fecha else None,
                "mesero": r.mesero,
                "estado": r.estado,
                "minutos_pasados": minutos,
                "comentarios": r.comentarios,
                "items": items_por_orden.get(r.id, []),
            }
            if r.estado == "pendiente":
                ordenes_pendientes.append(entrada)
            else:
                ordenes_preparando.append(entrada)

        return {
            "error": False,
            "contadores": {
                "pendientes": pendientes,
                "preparando": preparando,
                "completadas": completadas,
            },
            "ordenes_pendientes": ordenes_pendientes,
            "ordenes_preparando": ordenes_preparando,
        }

    async def actualizar_estado(
        self, body: CocinaEstadoRequest, user_id: int, ip: str | None
    ) -> dict[str, Any]:
        if body.estado not in ESTADOS_COCINA_VALIDOS:
            return {"error": True, "message": "Estado no válido"}

        orden = await self._repo.lock_orden(body.orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})

        mesa_num = orden.mesa
        await self._repo.set_estado_orden(body.orden_id, body.estado)

        if body.estado == "listo":
            await self._repo.marcar_items_listos_de_orden(body.orden_id)

        if body.estado == "cancelada":
            activas = await self._repo.contar_otras_activas(mesa_num, body.orden_id)
            if activas == 0:
                try:
                    num_int = int(mesa_num)
                    await self._repo.liberar_mesa_por_numero(num_int)
                except ValueError:
                    pass

        self._repo.log_actividad(
            user_id,
            f"Cambió estado de orden {body.orden_id} a {body.estado}",
            {"orden_id": body.orden_id, "estado": body.estado},
            ip,
        )
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("cocina", {"type": "cocina_update"}))
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Estado actualizado correctamente", "nuevo_estado": body.estado}

    async def rechazar_item(
        self, body: RechazarItemRequest, user_id: int, ip: str | None
    ) -> dict[str, Any]:
        orden = await self._repo.lock_orden(body.orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})

        producto = await self._repo.get_producto(body.producto_id)
        if producto is None:
            raise NotFoundError("Producto no encontrado", body={"error": True, "message": "Producto no encontrado"})

        cantidad = await self._repo.cantidad_activa_de_producto(body.orden_id, body.producto_id)
        if cantidad <= 0:
            raise BusinessRuleError(
                "El producto no está activo en esta orden",
                body={"error": True, "message": "El producto no está activo en esta orden o ya fue eliminado"},
            )

        from decimal import Decimal

        monto_restar = Decimal(str(producto.precio)) * cantidad
        nuevo_total = max(Decimal("0.00"), Decimal(str(orden.total)) - monto_restar)
        nota = f"\n[AGOTADO] Cocina canceló: {cantidad} x {producto.nombre}. Motivo: {body.motivo}"
        nuevos_comentarios = ((orden.comentarios or "") + nota).strip()

        await self._repo.actualizar_total_comentarios(body.orden_id, nuevo_total, nuevos_comentarios)
        await self._repo.eliminar_items_de_producto(body.orden_id, body.producto_id)
        self._repo.insertar_cancelacion(
            body.orden_id, body.producto_id, user_id, cantidad, "Cocina: Agotado", body.motivo
        )
        self._repo.log_actividad(
            user_id,
            f"Cocina rechazó item de orden {body.orden_id}",
            {"orden_id": body.orden_id, "producto_id": body.producto_id, "motivo": body.motivo},
            ip,
        )
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("cocina", {"type": "cocina_update"}))
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {
            "error": False,
            "message": f"Se notificó al mesero y se canceló el producto ({producto.nombre})",
        }

    async def marcar_items(
        self, body: MarcarItemsRequest, user_id: int, ip: str | None
    ) -> dict[str, Any]:
        orden = await self._repo.lock_orden(body.orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})

        items = await self._repo.items_marcables(body.orden_id, body.item_ids)
        if not items:
            raise BusinessRuleError(
                "Los productos ya fueron procesados o no existen",
                body={"error": True, "message": "Los productos ya fueron procesados o no existen"},
            )

        item_ids_validos = [item.id for item in items]
        await self._repo.set_estado_items(item_ids_validos, "listo")

        nombres: list[str] = []
        for item in items:
            nombre = await self._repo.nombre_producto(item.producto_id) if item.producto_id else None
            nombres.append(f"{item.cantidad}x {nombre or item.nombre_libre or 'Producto'}")

        lista_str = ", ".join(nombres)
        texto_noti = f"\n[LISTO] ¡Platillos Listos! {lista_str}"
        nuevos_comentarios = (texto_noti + "\n" + (orden.comentarios or "")).strip()
        await self._repo.actualizar_comentarios(body.orden_id, nuevos_comentarios)

        pendientes = await self._repo.contar_items_no_terminados(body.orden_id)
        if pendientes == 0 and orden.estado in ("pendiente", "preparacion"):
            await self._repo.set_estado_orden(body.orden_id, "listo")

        await self._repo.commit()
        asyncio.create_task(manager.broadcast("cocina", {"type": "cocina_update"}))
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Se notificó al mesero y se marcaron los platillos como listos"}

    async def revertir_item(
        self, body: RevertirItemRequest, user_id: int, ip: str | None
    ) -> dict[str, Any]:
        await self._repo.revertir_item(body.orden_id, body.item_id)
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("cocina", {"type": "cocina_update"}))
        return {"error": False, "message": "El platillo regresó a estado de preparación"}
