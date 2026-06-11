from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.serialization import fmt_date, fmt_datetime, money
from app.core.timeutils import now_mx
from app.domain.exceptions import NotFoundError
from app.models import Inventario, MovimientoInventario
from app.repositories.inventario_repository import InventarioRepository
from app.schemas.inventario import InventarioCreateRequest, InventarioUpdateRequest, MovimientoRequest


def _item(i: Inventario) -> dict[str, Any]:
    return {
        "id": i.id,
        "nombre": i.nombre,
        "descripcion": i.descripcion,
        "cantidad": money(i.cantidad),
        "unidad_medida": i.unidad_medida,
        "precio_unitario": money(i.precio_unitario),
        "categoria": i.categoria,
        "stock_minimo": money(i.stock_minimo),
        "fecha_caducidad": fmt_date(i.fecha_caducidad),
        "vincular_stock": int(i.vincular_stock) if i.vincular_stock is not None else 0,
        "proveedor": i.proveedor,
        "codigo": i.codigo,
        "ubicacion": i.ubicacion,
        "fecha_actualizacion": fmt_datetime(i.fecha_actualizacion),
    }


class InventarioService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = InventarioRepository(session)

    async def listar(
        self, buscar: str | None, categoria: str | None, stock_critico: str | None
    ) -> dict[str, Any]:
        items = await self._repo.listar(buscar, categoria, stock_critico == "1")
        rows = await self._repo.stats_rows()
        stats = {
            "total_items": len(rows),
            "total_valor": float(round(sum((r[0] * r[1] for r in rows), Decimal("0")), 2)),
            "stock_critico": sum(1 for r in rows if r[0] <= r[2]),
            "stock_bajo": sum(1 for r in rows if r[0] <= r[2] * Decimal("1.5")),
        }
        return {"success": True, "items": [_item(i) for i in items], "stats": stats}

    async def categorias(self) -> dict[str, Any]:
        return {"success": True, "categorias": await self._repo.categorias()}

    async def detalle(self, inventario_id: int) -> dict[str, Any]:
        item = await self._repo.get(inventario_id)
        if item is None:
            raise NotFoundError(
                "Item no encontrado.",
                body={"success": False, "message": "Item no encontrado."},
            )
        return {"success": True, "item": _item(item)}

    async def historial(self, inventario_id: int) -> dict[str, Any]:
        rows = await self._repo.historial(inventario_id)
        movimientos = [
            {
                "id": m.id,
                "inventario_id": m.inventario_id,
                "tipo_movimiento": m.tipo_movimiento,
                "cantidad": money(m.cantidad),
                "fecha": fmt_datetime(m.fecha),
                "usuario_id": m.usuario_id,
                "usuario_nombre": nombre,
                "motivo": m.motivo,
                "documento_referencia": m.documento_referencia,
            }
            for m, nombre in rows
        ]
        return {"success": True, "movimientos": movimientos}

    async def crear(self, body: InventarioCreateRequest) -> dict[str, Any]:
        item = await self._repo.crear(body.model_dump())
        await self._repo.commit()
        await self._repo.refresh(item)
        return {"success": True, "item": _item(item), "message": "Item creado correctamente."}

    async def actualizar(self, inventario_id: int, body: InventarioUpdateRequest) -> dict[str, Any]:
        await self._repo.actualizar(inventario_id, body.model_dump(exclude_unset=True))
        await self._repo.commit()
        item = await self._repo.get(inventario_id)
        return {
            "success": True,
            "item": _item(item) if item else None,
            "message": "Item actualizado.",
        }

    async def eliminar(self, inventario_id: int) -> dict[str, Any]:
        await self._repo.eliminar(inventario_id)
        await self._repo.commit()
        return {"success": True, "message": "Item eliminado correctamente."}

    async def registrar_movimiento(self, body: MovimientoRequest, usuario_id: int) -> dict[str, Any]:
        item = await self._repo.get(body.inventario_id)
        if item is None:
            raise NotFoundError(
                "Item no encontrado.",
                body={"success": False, "message": "Item no encontrado."},
            )

        if body.tipo_movimiento == "entrada":
            nueva_cantidad = item.cantidad + body.cantidad
        elif body.tipo_movimiento == "salida":
            nueva_cantidad = max(Decimal("0"), item.cantidad - body.cantidad)
        else:
            nueva_cantidad = body.cantidad

        await self._repo.actualizar(
            body.inventario_id,
            {"cantidad": nueva_cantidad, "fecha_actualizacion": now_mx()},
        )
        self._repo.agregar_movimiento(
            MovimientoInventario(
                inventario_id=body.inventario_id,
                tipo_movimiento=body.tipo_movimiento,
                cantidad=body.cantidad,
                usuario_id=usuario_id,
                motivo=body.motivo,
                documento_referencia=body.documento_referencia,
                fecha=now_mx(),
            )
        )
        await self._repo.commit()
        await self._repo.refresh(item)
        return {"success": True, "item": _item(item), "message": "Movimiento registrado."}
