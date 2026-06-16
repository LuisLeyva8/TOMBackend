import asyncio
import re
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import manager
from app.core.serialization import fmt_datetime
from app.core.timeutils import now_mx
from app.domain.exceptions import BusinessRuleError, ForbiddenError, NotFoundError
from app.domain.roles import Rol
from app.models import Orden, OrdenItem, Usuario
from app.repositories.ordenes_repository import ESTADOS_ACTIVOS, OrdenesRepository


def _orden_dict(row: Any, items_count: int = 0) -> dict[str, Any]:
    mesero_u = getattr(row, "mesero_usuario", None)
    return {
        "id": int(row.id),
        "mesa": row.mesa,
        "estado": row.estado,
        "total": float(row.total),
        "fecha": fmt_datetime(row.fecha),
        "comentarios": row.comentarios,
        "mesero_id": row.mesero_id,
        "mesero_usuario": mesero_u,
        "mesero_nombre": mesero_u,
        "nombre_mesero": mesero_u,
        "items_count": items_count,
    }


def _orden_model_dict(orden: Orden, items: list[Any]) -> dict[str, Any]:
    mesero = orden.mesero
    nombre_completo = "N/A"
    if mesero:
        nombre_completo = f"{mesero.nombre} {mesero.apellido or ''}".strip() if mesero.nombre else mesero.usuario

    descuento_items = sum(float(it.get("descuento_monto", 0)) for it in items if isinstance(it, dict))
    descuento_orden = float(orden.descuento_monto or 0)
    descuento_total = descuento_items + descuento_orden

    return {
        "id": orden.id,
        "mesa": orden.mesa,
        "estado": orden.estado,
        "total": float(orden.total),
        "subtotal": float(orden.subtotal or orden.total),
        "descuento_tipo": orden.descuento_tipo,
        "descuento_valor": float(orden.descuento_valor) if orden.descuento_valor is not None else None,
        "descuento_monto": descuento_orden,
        "descuento": descuento_total,
        "propina_monto": float(orden.propina_monto or 0),
        "propina_porcentaje": orden.propina_porcentaje,
        "pagos_detalle": orden.pagos_detalle,
        "metodo_pago": orden.metodo_pago,
        "comentarios": orden.comentarios,
        "fecha": fmt_datetime(orden.fecha),
        "fecha_completado": fmt_datetime(orden.fecha_completado),
        "mesero_id": orden.mesero_id,
        "mesero_usuario": mesero.usuario if mesero else None,
        "mesero_nombre": nombre_completo,
        "nombre_mesero": nombre_completo,
        "items": items,
    }


class OrdenesService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = OrdenesRepository(session)

    def _es_admin(self, user: Usuario) -> bool:
        return user.categoria_id == Rol.ADMIN

    def _es_caja(self, user: Usuario) -> bool:
        return user.categoria_id == Rol.CAJERO

    async def index(
        self,
        user: Usuario,
        *,
        fecha: str | None,
        mesa: str | None,
        estado: str | None,
        mesero_id: str | None,
        limit: int,
        offset: int,
    ) -> dict[str, Any]:
        es_admin = self._es_admin(user)
        es_mesero = user.categoria_id == Rol.MESERO
        mid: int | None = None
        if es_admin and mesero_id:
            try:
                mid = int(mesero_id)
            except ValueError:
                mid = None
        elif es_mesero:
            mid = None

        rows, total = await self._repo.listar(
            mesero_id=user.id if es_mesero else mid,
            fecha=fecha,
            mesa=mesa,
            estado=estado,
            solo_propio=es_mesero,
            limpiar_historial_at=user.limpiar_historial_at,
            limit=limit,
            offset=offset,
        )

        mesas_f = await self._repo.mesas_distintas()
        fechas_f = await self._repo.fechas_distintas()
        meseros_f: list[Any] = []
        if es_admin:
            meseros_f = [{"id": r.id, "nombre": r.nombre} for r in await self._repo.meseros_lista()]

        ordenes = [_orden_dict(r, getattr(r, "items_count", 0)) for r in rows]
        return {
            "error": False,
            "ordenes": ordenes,
            "total_resultados": total,
            "filtros": {"mesas": mesas_f, "fechas": fechas_f, "meseros": meseros_f},
        }

    async def activas(self, user: Usuario) -> dict[str, Any]:
        solo_id: int | None = None
        if not self._es_admin(user) and not self._es_caja(user):
            solo_id = user.id
        rows = await self._repo.ordenes_activas_hoy(solo_id)
        return {"error": False, "ordenes": [_orden_dict(r, getattr(r, "items_count", 0)) for r in rows]}

    async def get_mesas(self, user: Usuario) -> dict[str, Any]:
        activas, mesas, tipo = await self._repo.mesas_con_ordenes()

        mesas_hijas: dict[int, list[Any]] = {}
        for m in mesas:
            if m.mesa_padre_id:
                mesas_hijas.setdefault(m.mesa_padre_id, []).append(m)

        resultado = []
        for m in mesas:
            if m.mesa_padre_id is not None:
                continue
            numero_orig = str(m.numero)
            capacidad = m.capacidad or 4
            numero_display = numero_orig
            for hija in mesas_hijas.get(m.id, []):
                numero_display += f", {hija.numero}"
                capacidad += hija.capacidad or 4

            orden_activa = activas.get(numero_orig)
            orden_activa_dict: dict[str, Any] | None = None
            if orden_activa:
                orden_activa_dict = {
                    "orden_id": orden_activa.orden_id,
                    "mesero_id": orden_activa.mesero_id,
                    "estado": orden_activa.estado,
                    "total": orden_activa.total,
                    "fecha": fmt_datetime(orden_activa.fecha),
                    "comentarios": orden_activa.comentarios,
                    "items_listos": orden_activa.items_listos,
                }

            puedo_operar = False
            if self._es_admin(user) or self._es_caja(user):
                puedo_operar = True
            elif m.estado == "libre":
                puedo_operar = True
            else:
                puedo_operar = (m.mesero_id == user.id) or bool(
                    orden_activa and orden_activa.mesero_id == user.id
                )

            resultado.append(
                {
                    "id": m.id,
                    "numero": numero_display,
                    "numeroOriginal": numero_orig,
                    "capacidad": capacidad,
                    "estado": m.estado,
                    "mesero_id": m.mesero_id,
                    "qr_token": m.qr_token,
                    "mesa_padre_id": m.mesa_padre_id,
                    "orden_activa": orden_activa_dict,
                    "puedo_operar": puedo_operar,
                }
            )

        return {"error": False, "mesas": resultado, "tipo_asignacion": tipo}

    async def get_productos(self) -> dict[str, Any]:
        rows = await self._repo.productos_habilitados()
        grupos_map = await self._repo.grupos_modificadores_por_producto([r.id for r in rows])
        productos = []
        for r in rows:
            grupos = []
            for g in grupos_map.get(r.id, []):
                mods_activos = sorted(
                    (m for m in g.modificadores if m.activo), key=lambda m: (m.orden, m.id)
                )
                if not mods_activos:
                    continue
                grupos.append(
                    {
                        "id": g.id,
                        "nombre": g.nombre,
                        "seleccion_multiple": bool(g.seleccion_multiple),
                        "modificadores": [
                            {
                                "id": m.id,
                                "nombre": m.nombre,
                                "precio_extra": float(m.precio_extra or 0),
                                "por_defecto": bool(m.por_defecto),
                            }
                            for m in mods_activos
                        ],
                    }
                )
            productos.append(
                {
                    "id": r.id,
                    "nombre": r.nombre,
                    "descripcion": r.descripcion,
                    "precio": float(r.precio),
                    "categoria": r.categoria,
                    "imagen_path": r.imagen,
                    "habilitado": r.habilitado,
                    "grupos_modificadores": grupos,
                }
            )
        categorias = list(dict.fromkeys(p["categoria"] for p in productos))
        return {"error": False, "productos": productos, "categorias": categorias}

    async def mis_ordenes(self, user: Usuario, fecha: str | None) -> dict[str, Any]:
        rows, _ = await self._repo.listar(
            mesero_id=user.id if not self._es_admin(user) else None,
            fecha=fecha,
            mesa=None,
            estado=None,
            solo_propio=not self._es_admin(user),
            limpiar_historial_at=user.limpiar_historial_at,
            limit=500,
            offset=0,
        )
        return {"error": False, "ordenes": [_orden_dict(r, getattr(r, "items_count", 0)) for r in rows]}

    async def limpiar_historial(self, user_id: int) -> dict[str, Any]:
        await self._repo.update_limpiar_historial(user_id)
        await self._repo.commit()
        return {"error": False, "message": "Historial de órdenes limpiado"}

    async def detalle(self, orden_id: int) -> dict[str, Any]:
        orden = await self._repo.get_orden_con_items(orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})
        items_rows = await self._repo.items_de_orden(orden_id)
        mods_map = await self._repo.modificadores_de_items([r.id for r in items_rows])
        items = []
        for r in items_rows:
            nombre = r.nombre_libre or r.producto_nombre or ""
            precio = float(r.precio_libre or r.precio_unitario or r.producto_precio or 0)
            subtotal = precio * r.cantidad
            items.append(
                {
                    "id": r.id,
                    "producto_id": r.producto_id,
                    "promo_id": r.promo_id,
                    "cantidad": r.cantidad,
                    "nombre": nombre,
                    "precio": precio,
                    "subtotal": subtotal,
                    "descuento_tipo": r.descuento_tipo,
                    "descuento_valor": float(r.descuento_valor) if r.descuento_valor else None,
                    "descuento_monto": float(r.descuento_monto or 0),
                    "item_estado": r.estado,
                    "notas": r.notas,
                    "motivo_rechazo": r.motivo_rechazo,
                    "modificadores": mods_map.get(r.id, []),
                }
            )
        return {"error": False, "orden": _orden_model_dict(orden, items)}

    async def crear(self, user: Usuario, mesa: str, items_input: list[dict[str, Any]], comentarios: str, ip: str | None) -> dict[str, Any]:
        if await self._repo.orden_por_pagar_hoy(mesa):
            raise BusinessRuleError(
                "La cuenta de esta mesa ya fue cerrada. Espera a que caja la procese.",
                body={"error": True, "message": "La cuenta de esta mesa ya fue cerrada. Espera a que caja la procese."},
            )

        items_data, total = await self._procesar_items(items_input)
        if not items_data:
            raise BusinessRuleError(
                "No se seleccionaron productos válidos.",
                body={"error": True, "message": "No se seleccionaron productos válidos."},
            )

        orden = await self._repo.crear_orden(user.id, mesa, comentarios, total, items_data)
        self._repo.log_actividad(user.id, f"Creó orden para mesa {mesa}", {"mesa": mesa, "orden_id": orden.id}, ip)
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("cocina", {"type": "cocina_update"}))
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Orden creada exitosamente", "orden_id": orden.id, "total": float(orden.total)}

    async def agregar_items(
        self, orden_id: int, items_input: list[dict[str, Any]], user_id: int, ip: str | None
    ) -> dict[str, Any]:
        orden = await self._repo.get_orden(orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})
        if orden.estado in ("por_pagar", "completada", "cancelada"):
            raise BusinessRuleError(
                f"No se pueden agregar productos a una orden en estado {orden.estado}",
                body={"error": True, "message": f"No se pueden agregar productos a una orden en estado {orden.estado}"},
            )

        items_data, total_adicional = await self._procesar_items(items_input)
        if not items_data:
            raise BusinessRuleError(
                "No se seleccionaron productos válidos.",
                body={"error": True, "message": "No se seleccionaron productos válidos."},
            )

        await self._repo.agregar_items(orden, items_data, total_adicional)
        self._repo.log_actividad(user_id, f"Agregó items a orden {orden_id}", {"orden_id": orden_id}, ip)
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("cocina", {"type": "cocina_update"}))
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        nuevo_total = float(Decimal(str(orden.total)) + total_adicional)
        return {"error": False, "message": "Productos agregados correctamente", "total": nuevo_total}

    async def cancelar(self, orden_id: int, motivo: str, comentarios: str, user: Usuario, ip: str | None) -> dict[str, Any]:
        orden = await self._repo.lock_orden(orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})
        if not self._es_admin(user) and orden.mesero_id != user.id:
            raise ForbiddenError("Sin permiso para cancelar esta orden", body={"error": True, "message": "Sin permiso para cancelar esta orden"})
        if orden.estado in ("completada", "cancelada"):
            raise BusinessRuleError(
                f"No se puede cancelar una orden en estado {orden.estado}",
                body={"error": True, "message": f"No se puede cancelar una orden en estado {orden.estado}"},
            )

        nuevo_comentario = (
            ((orden.comentarios or "") + "\n" if orden.comentarios else "") + f"[Cancelada] Motivo: {motivo} | {comentarios}"
        )
        await self._repo.set_estado_orden(orden_id, "cancelada", {"comentarios": nuevo_comentario.strip()})
        await self._repo.cancelar_items_orden(orden_id)
        dinamica = await self._repo.get_tipo_asignacion() == "dinamica"
        await self._repo.liberar_mesa(orden.mesa, dinamica)
        self._repo.log_actividad(user.id, f"Canceló orden {orden_id}", {"orden_id": orden_id}, ip)
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("cocina", {"type": "cocina_update"}))
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Orden cancelada correctamente"}

    async def cancelar_item(
        self, orden_id: int, producto_id: int, cantidad: int, motivo: str, comentarios: str | None, user_id: int, ip: str | None
    ) -> dict[str, Any]:
        nuevo_total = await self._repo.cancelar_item_activo(orden_id, producto_id, cantidad, motivo, comentarios, user_id)
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("cocina", {"type": "cocina_update"}))
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Producto cancelado correctamente", "nuevo_total": float(nuevo_total)}

    async def cerrar_cuenta(self, orden_id: int) -> dict[str, Any]:
        orden = await self._repo.get_orden(orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})
        if orden.estado in ("completada", "cancelada"):
            raise BusinessRuleError(
                "La orden ya está finalizada.",
                body={"error": True, "message": "La orden ya está finalizada."},
            )
        pendientes = await self._repo.contar_items_pendientes(orden_id)
        if pendientes > 0:
            raise BusinessRuleError(
                "No se puede cerrar la cuenta. Hay productos pendientes de entrega.",
                body={"error": True, "message": "No se puede cerrar la cuenta. Hay productos pendientes de entrega."},
            )
        await self._repo.set_estado_orden(orden_id, "por_pagar")
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Cuenta cerrada y lista para cobrar"}

    async def dividir_cuenta(
        self, orden_id: int, subcuentas: list[dict[str, Any]], user_id: int, ip: str | None
    ) -> dict[str, Any]:
        if len(subcuentas) < 2:
            raise BusinessRuleError(
                "Se requieren al menos 2 subcuentas para dividir",
                body={"error": True, "message": "Se requieren al menos 2 subcuentas para dividir"},
            )
        orden = await self._repo.lock_orden(orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})
        if orden.estado in ("completada", "cancelada"):
            raise BusinessRuleError(
                "La orden no se puede dividir en su estado actual",
                body={"error": True, "message": "La orden no se puede dividir en su estado actual"},
            )

        items_rows = await self._repo.items_de_orden(orden_id)
        items_map = {r.id: r for r in items_rows}
        mods_map = await self._repo.modificadores_de_items([r.id for r in items_rows])
        mesa_base = re.sub(r"[a-zA-Z]+$", "", orden.mesa)
        nuevas_ordenes: list[int] = []

        for sc in subcuentas:
            sufijo = str(sc.get("mesa_sufijo", "")).strip().upper()
            nueva_mesa = mesa_base + sufijo

            nueva_orden = await self._repo.crear_orden(
                orden.mesero_id,
                nueva_mesa,
                f"Subcuenta ({sufijo}) de mesa #{orden_id}. {orden.comentarios or ''}",
                Decimal("0.00"),
                [],
            )

            nuevo_total = Decimal("0.00")
            for it in sc.get("items", []):
                item_orig = items_map.get(int(it.get("item_id", 0)))
                if item_orig is None:
                    continue
                cant = int(it.get("cantidad", 0))
                precio = Decimal(str(item_orig.precio_unitario or item_orig.producto_precio or 0))
                sub_items = [
                    {
                        "producto_id": item_orig.producto_id,
                        "promo_id": item_orig.promo_id,
                        "nombre_libre": item_orig.nombre_libre,
                        "precio_libre": item_orig.precio_libre,
                        "cantidad": cant,
                        "precio_unitario": precio,
                        "notas": item_orig.notas,
                        "modificadores": mods_map.get(item_orig.id, []),
                    }
                ]
                await self._repo.agregar_items(nueva_orden, sub_items, precio * cant)
                nuevo_total += precio * cant

            await self._repo.set_estado_orden(
                nueva_orden.id,
                "entregado",
                {"total": nuevo_total},
            )
            nuevas_ordenes.append(nueva_orden.id)

        await self._repo.set_estado_orden(
            orden_id,
            "completada",
            {"comentarios": f"Cuenta dividida en {len(nuevas_ordenes)} subcuentas.", "total": Decimal("0.00")},
        )
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Cuenta dividida con éxito", "nuevas_ordenes": nuevas_ordenes}

    async def completar(self, orden_id: int, user_id: int, ip: str | None) -> dict[str, Any]:
        orden = await self._repo.get_orden(orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})
        if orden.estado == "completada":
            return {"error": False, "message": "La orden ya estaba completada"}
        await self._repo.set_estado_orden(orden_id, "completada", {"fecha_completado": now_mx()})
        dinamica = await self._repo.get_tipo_asignacion() == "dinamica"
        await self._repo.liberar_mesa(orden.mesa, dinamica)
        self._repo.log_actividad(user_id, f"Completó orden {orden_id}", {"orden_id": orden_id}, ip)
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Orden completada y mesa liberada"}

    async def generar_precuenta(self, orden_id: int) -> dict[str, Any]:
        orden = await self._repo.get_orden_con_items(orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})
        items_rows = await self._repo.items_de_orden(orden_id)
        mods_map = await self._repo.modificadores_de_items([r.id for r in items_rows])

        items_arr: list[dict[str, Any]] = []
        subtotal = Decimal("0.00")
        descuento_items = Decimal("0.00")
        for r in items_rows:
            if r.estado == "cancelada":
                continue
            precio = Decimal(str(r.precio_unitario or r.producto_precio or r.precio_libre or 0))
            subtotal += precio * r.cantidad
            item_desc = Decimal(str(r.descuento_monto or 0))
            descuento_items += item_desc
            items_arr.append(
                {
                    "cantidad": r.cantidad,
                    "nombre_producto": r.nombre_libre or r.producto_nombre or "Producto",
                    "precio": float(precio),
                    "notas": r.notas,
                    "modificadores": mods_map.get(r.id, []),
                    "descuento_monto": float(item_desc),
                    "descuento_tipo": r.descuento_tipo,
                    "descuento_valor": float(r.descuento_valor) if r.descuento_valor else None,
                }
            )

        descuento_orden = self._calcular_descuento(orden, subtotal)
        descuento_total = descuento_items + descuento_orden
        total = subtotal - descuento_total
        await self._repo.set_estado_orden(
            orden_id, "precuenta", {"subtotal": subtotal, "descuento_monto": descuento_orden, "total": total}
        )
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        mesero = orden.mesero
        return {
            "error": False,
            "message": "Precuenta generada con éxito.",
            "orden": {
                "id": orden_id,
                "mesa": orden.mesa,
                "mesero": mesero.usuario if mesero else "Desconocido",
                "created_at": fmt_datetime(orden.fecha),
                "subtotal": float(subtotal),
                "descuento_tipo": orden.descuento_tipo,
                "descuento_valor": float(orden.descuento_valor) if orden.descuento_valor is not None else None,
                "descuento": float(descuento_total),
                "total": float(total),
                "items": items_arr,
            },
        }

    async def capturar_pago(
        self,
        orden_id: int,
        pagos_detalle: list[dict[str, Any]],
        propina_monto: float,
        propina_porcentaje: str | None,
    ) -> dict[str, Any]:
        orden = await self._repo.get_orden(orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})
        if not pagos_detalle:
            raise BusinessRuleError(
                "Debe indicar al menos un método de pago.",
                body={"error": True, "message": "Debe indicar al menos un método de pago."},
            )

        # orden.total ya refleja el descuento si fue aplicado; subtotal queda
        # como referencia previa al descuento.
        base = float(orden.total or 0)
        if not base:
            base = float(orden.subtotal or 0)
        total_esperado = base + propina_monto
        suma_pagos = sum(float(p.get("monto", 0)) for p in pagos_detalle)
        if abs(suma_pagos - total_esperado) > 0.05:
            raise BusinessRuleError(
                f"La suma de los pagos (${suma_pagos:.2f}) no coincide con el total esperado (${total_esperado:.2f}).",
                body={"error": True, "message": f"La suma de los pagos (${suma_pagos:.2f}) no coincide con el total esperado (${total_esperado:.2f})."},
            )

        await self._repo.set_estado_orden(
            orden_id,
            "pago_capturado",
            {
                "propina_monto": Decimal(str(propina_monto)),
                "propina_porcentaje": propina_porcentaje,
                "pagos_detalle": pagos_detalle,
                "total": Decimal(str(total_esperado)),
            },
        )
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {
            "error": False,
            "message": "Pago capturado correctamente. Esperando confirmación en caja.",
            "total": total_esperado,
            "propina": propina_monto,
        }

    async def cobrar(self, orden_id: int, metodo_pago_simple: str | None, ip: str | None) -> dict[str, Any]:
        orden = await self._repo.get_orden(orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})

        pagos_detalle: list[dict[str, Any]] = orden.pagos_detalle or []
        if not pagos_detalle:
            metodo = metodo_pago_simple or "Efectivo"
            pagos_detalle = [{"metodo": metodo, "monto": float(orden.total)}]

        metodos_resumen: dict[str, float] = {}
        for p in pagos_detalle:
            metodo = p.get("metodo") or p.get("nombre") or "Otro"
            monto = float(p.get("monto", 0))
            metodos_resumen[metodo] = metodos_resumen.get(metodo, 0.0) + monto

        if len(metodos_resumen) > 1:
            metodo_principal = "mixto"
        elif metodos_resumen:
            metodo_principal = max(metodos_resumen, key=lambda k: metodos_resumen[k])
        else:
            metodo_principal = "Efectivo"

        await self._repo.upsert_facturacion(orden_id, metodo_principal.lower())
        await self._repo.insertar_historial(orden, metodos_resumen, metodo_principal)
        await self._repo.set_estado_orden(
            orden_id, "completada", {"fecha_completado": now_mx(), "metodo_pago": metodo_principal.lower()}
        )
        dinamica = await self._repo.get_tipo_asignacion() == "dinamica"
        await self._repo.liberar_mesa(orden.mesa, dinamica)
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Orden cobrada exitosamente", "total": float(orden.total)}

    async def get_metodos_pago(self) -> dict[str, Any]:
        rows = await self._repo.metodos_pago()
        if rows:
            return {"error": False, "metodos": [{"id": r.id, "nombre": r.nombre, "icono": r.icono} for r in rows]}
        return {
            "error": False,
            "metodos": [
                {"id": 1, "nombre": "Efectivo", "icono": "payments"},
                {"id": 2, "nombre": "Tarjeta", "icono": "credit_card"},
                {"id": 3, "nombre": "Transferencia", "icono": "qr_code_scanner"},
                {"id": 4, "nombre": "Vales", "icono": "local_offer"},
            ],
        }

    async def entregar_item(self, orden_id: int, producto_id: int) -> dict[str, Any]:
        item = await self._repo.get_item_listo(orden_id, producto_id)
        if item is None:
            raise NotFoundError("Producto no está listo", body={"error": True, "message": "Producto no encontrado o no está listo"})
        await self._repo.set_estado_item(item.id, "entregado")
        pendientes = await self._repo.contar_items_pendientes(orden_id)
        if pendientes == 0:
            await self._repo.set_estado_orden(orden_id, "entregado")
            await self._repo.commit()
            asyncio.create_task(manager.broadcast("cocina", {"type": "cocina_update"}))
            asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
            return {"error": False, "message": "Producto entregado. Orden completa entregada.", "orden_entregada": True}
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("cocina", {"type": "cocina_update"}))
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Producto marcado como entregado.", "orden_entregada": False}

    async def entregar_todo(self, orden_id: int) -> dict[str, Any]:
        await self._repo.marcar_listos_como_entregados(orden_id)
        pendientes = await self._repo.contar_items_pendientes(orden_id)
        if pendientes == 0:
            await self._repo.set_estado_orden(orden_id, "entregado")
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("cocina", {"type": "cocina_update"}))
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Todos los productos listos han sido entregados"}

    async def acusar_notificacion(self, orden_id: int) -> dict[str, Any]:
        orden = await self._repo.get_orden(orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})
        lineas = (orden.comentarios or "").split("\n")
        filtradas = [l for l in lineas if not re.search(r"\[AGOTADO\]|\[LLAMADO\]|\[LISTO\]", l)]
        await self._repo.set_estado_orden(orden_id, orden.estado, {"comentarios": "\n".join(filtradas)})
        await self._repo.commit()
        return {"error": False, "message": "Notificación reconocida y limpiada."}

    # --- Mover platillos entre mesas ---

    # Estados en los que la cuenta ya está en proceso de cobro o finalizada:
    # no se permite mover platillos ni alterar el ticket.
    _ESTADOS_NO_MODIFICABLES = ("por_pagar", "precuenta", "pago_capturado", "completada", "cancelada")

    async def mover_items(
        self,
        orden_id: int,
        mesa_destino_id: int,
        items_input: list[dict[str, Any]],
        user: Usuario,
        ip: str | None,
    ) -> dict[str, Any]:
        if not items_input:
            raise BusinessRuleError(
                "Debe seleccionar al menos un platillo a mover.",
                body={"error": True, "message": "Debe seleccionar al menos un platillo a mover."},
            )

        origen = await self._repo.lock_orden(orden_id)
        if origen is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})
        if not self._es_admin(user) and origen.mesero_id != user.id:
            raise ForbiddenError(
                "Sin permiso para mover platillos de esta orden",
                body={"error": True, "message": "Sin permiso para mover platillos de esta orden"},
            )
        if origen.estado in self._ESTADOS_NO_MODIFICABLES:
            raise BusinessRuleError(
                f"No se pueden mover platillos de una orden en estado {origen.estado}",
                body={"error": True, "message": f"No se pueden mover platillos de una orden en estado {origen.estado}"},
            )
        if Decimal(str(origen.descuento_monto or 0)) > 0:
            raise BusinessRuleError(
                "La orden origen tiene un descuento aplicado. Retíralo antes de mover platillos.",
                body={"error": True, "message": "La orden origen tiene un descuento aplicado. Retíralo antes de mover platillos."},
            )

        mesa_destino = await self._repo.get_mesa_por_id(mesa_destino_id)
        if mesa_destino is None:
            raise NotFoundError("Mesa destino no encontrada", body={"error": True, "message": "Mesa destino no encontrada"})
        mesa_destino_numero = str(mesa_destino.numero)
        if mesa_destino_numero == str(origen.mesa).split(",")[0].strip():
            raise BusinessRuleError(
                "La mesa destino es la misma que la mesa origen.",
                body={"error": True, "message": "La mesa destino es la misma que la mesa origen."},
            )
        if mesa_destino.estado in ("reservada", "mantenimiento"):
            raise BusinessRuleError(
                f"La mesa destino está en estado {mesa_destino.estado}.",
                body={"error": True, "message": f"La mesa destino está en estado {mesa_destino.estado}."},
            )

        destino = await self._repo.orden_activa_en_mesa(mesa_destino_numero)
        destino_creada = False
        if destino is not None:
            if destino.estado in self._ESTADOS_NO_MODIFICABLES:
                raise BusinessRuleError(
                    f"La cuenta de la mesa destino está en estado {destino.estado} y no admite platillos.",
                    body={"error": True, "message": f"La cuenta de la mesa destino está en estado {destino.estado} y no admite platillos."},
                )
            if Decimal(str(destino.descuento_monto or 0)) > 0:
                raise BusinessRuleError(
                    "La orden destino tiene un descuento aplicado. Retíralo antes de mover platillos.",
                    body={"error": True, "message": "La orden destino tiene un descuento aplicado. Retíralo antes de mover platillos."},
                )
        else:
            destino = await self._repo.crear_orden(
                origen.mesero_id, mesa_destino_numero, "", Decimal("0.00"), []
            )
            await self._repo.ocupar_mesa(
                mesa_destino.id, origen.mesero_id if mesa_destino.mesero_id is None else None
            )
            destino_creada = True

        total_movido = Decimal("0.00")
        movidos: list[str] = []
        for sel in items_input:
            item = await self._repo.get_item(int(sel.get("item_id", 0)))
            if item is None or item.orden_id != orden_id:
                raise NotFoundError(
                    "Platillo no encontrado en la orden",
                    body={"error": True, "message": "Platillo no encontrado en la orden"},
                )
            if item.estado in ("cancelada", "cancelado"):
                raise BusinessRuleError(
                    "No se puede mover un platillo cancelado.",
                    body={"error": True, "message": "No se puede mover un platillo cancelado."},
                )
            cantidad = int(sel.get("cantidad", 0))
            if cantidad < 1 or cantidad > item.cantidad:
                raise BusinessRuleError(
                    "Cantidad a mover inválida.",
                    body={"error": True, "message": "Cantidad a mover inválida."},
                )

            precio = Decimal(str(item.precio_unitario or item.precio_libre or 0))
            nombre = item.nombre_libre or (item.producto.nombre if item.producto else "Producto")

            if cantidad == item.cantidad:
                await self._repo.reasignar_item(item.id, destino.id)
            else:
                # Movimiento parcial: se divide el renglón conservando estado,
                # notas y snapshot de modificadores.
                await self._repo.set_cantidad_item(item.id, item.cantidad - cantidad)
                mods = (await self._repo.modificadores_de_items([item.id])).get(item.id, [])
                await self._repo.agregar_items(
                    destino,
                    [
                        {
                            "producto_id": item.producto_id,
                            "promo_id": item.promo_id,
                            "nombre_libre": item.nombre_libre,
                            "precio_libre": item.precio_libre,
                            "cantidad": cantidad,
                            "precio_unitario": item.precio_unitario,
                            "notas": item.notas,
                            "modificadores": mods,
                            "estado": item.estado,
                        }
                    ],
                    Decimal("0.00"),
                )

            total_movido += precio * cantidad
            movidos.append(f"{cantidad}x {nombre}")
            self._repo.insertar_movimiento_item(
                orden_origen_id=orden_id,
                orden_destino_id=destino.id,
                mesa_origen=origen.mesa,
                mesa_destino=mesa_destino_numero,
                producto_id=item.producto_id,
                descripcion=nombre,
                cantidad=cantidad,
                usuario_id=user.id,
            )

        nuevo_total_origen = max(Decimal("0.00"), Decimal(str(origen.total)) - total_movido)
        nuevo_total_destino = Decimal(str(destino.total)) + total_movido
        await self._repo.set_estado_orden(orden_id, origen.estado, {"total": nuevo_total_origen})
        await self._repo.set_estado_orden(destino.id, destino.estado, {"total": nuevo_total_destino})

        origen_vacia = await self._repo.contar_items_activos(orden_id) == 0
        if origen_vacia:
            comentario = (
                ((origen.comentarios or "") + "\n" if origen.comentarios else "")
                + f"[Platillos movidos a mesa {mesa_destino_numero}]"
            )
            await self._repo.set_estado_orden(orden_id, "cancelada", {"comentarios": comentario.strip()})
            dinamica = await self._repo.get_tipo_asignacion() == "dinamica"
            await self._repo.liberar_mesa(origen.mesa, dinamica)

        self._repo.log_actividad(
            user.id,
            f"Movió platillos de mesa {origen.mesa} a mesa {mesa_destino_numero}",
            {
                "orden_origen": orden_id,
                "orden_destino": destino.id,
                "items": movidos,
                "monto": float(total_movido),
            },
            ip,
        )
        await self._repo.commit()
        return {
            "error": False,
            "message": f"Platillos movidos a la mesa {mesa_destino_numero}.",
            "orden_origen_id": orden_id,
            "orden_destino_id": destino.id,
            "orden_destino_creada": destino_creada,
            "orden_origen_cerrada": origen_vacia,
            "total_origen": float(nuevo_total_origen),
            "total_destino": float(nuevo_total_destino),
        }

    # --- Descuentos ---

    def _calcular_descuento(self, orden: Orden, subtotal: Decimal) -> Decimal:
        if not orden.descuento_tipo:
            return Decimal("0.00")
        valor = Decimal(str(orden.descuento_valor or 0))
        if orden.descuento_tipo == "porcentaje":
            descuento = (subtotal * valor / Decimal("100")).quantize(Decimal("0.01"))
        else:
            descuento = valor
        return min(descuento, subtotal)

    async def aplicar_descuento(
        self, orden_id: int, tipo: str, valor: float, motivo: str | None, user: Usuario, ip: str | None
    ) -> dict[str, Any]:
        if tipo not in ("porcentaje", "monto"):
            raise BusinessRuleError(
                "Tipo de descuento inválido.",
                body={"error": True, "message": "Tipo de descuento inválido. Use 'porcentaje' o 'monto'."},
            )
        valor_dec = Decimal(str(valor))
        if valor_dec <= 0:
            raise BusinessRuleError(
                "El descuento debe ser mayor a cero.",
                body={"error": True, "message": "El descuento debe ser mayor a cero."},
            )
        if tipo == "porcentaje" and valor_dec > 100:
            raise BusinessRuleError(
                "El porcentaje de descuento no puede ser mayor a 100%.",
                body={"error": True, "message": "El porcentaje de descuento no puede ser mayor a 100%."},
            )

        orden = await self._repo.lock_orden(orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})
        if orden.estado in ("completada", "cancelada", "pago_capturado"):
            raise BusinessRuleError(
                f"No se puede aplicar descuento a una orden en estado {orden.estado}",
                body={"error": True, "message": f"No se puede aplicar descuento a una orden en estado {orden.estado}"},
            )

        # Subtotal real a partir de los items activos (no confiar en totales previos).
        items_rows = await self._repo.items_de_orden(orden_id)
        subtotal = Decimal("0.00")
        for r in items_rows:
            if r.estado in ("cancelada", "cancelado"):
                continue
            precio = Decimal(str(r.precio_unitario or r.producto_precio or r.precio_libre or 0))
            subtotal += precio * r.cantidad

        if subtotal <= 0:
            raise BusinessRuleError(
                "La orden no tiene consumo sobre el cual aplicar descuento.",
                body={"error": True, "message": "La orden no tiene consumo sobre el cual aplicar descuento."},
            )
        if tipo == "monto" and valor_dec > subtotal:
            raise BusinessRuleError(
                "El descuento no puede ser mayor al subtotal de la cuenta.",
                body={"error": True, "message": f"El descuento no puede ser mayor al subtotal (${float(subtotal):.2f})."},
            )

        if tipo == "porcentaje":
            monto = (subtotal * valor_dec / Decimal("100")).quantize(Decimal("0.01"))
        else:
            monto = valor_dec.quantize(Decimal("0.01"))
        total = subtotal - monto

        await self._repo.set_estado_orden(
            orden_id,
            orden.estado,
            {
                "subtotal": subtotal,
                "descuento_tipo": tipo,
                "descuento_valor": valor_dec,
                "descuento_monto": monto,
                "total": total,
            },
        )
        self._repo.insertar_descuento(
            orden_id=orden_id,
            tipo=tipo,
            valor=valor_dec,
            monto=monto,
            subtotal_previo=subtotal,
            total_final=total,
            usuario_id=user.id,
            motivo=motivo,
        )
        self._repo.log_actividad(
            user.id,
            f"Aplicó descuento a orden {orden_id}",
            {"orden_id": orden_id, "tipo": tipo, "valor": float(valor_dec), "monto": float(monto)},
            ip,
        )
        await self._repo.commit()
        return {
            "error": False,
            "message": "Descuento aplicado correctamente.",
            "subtotal": float(subtotal),
            "descuento": float(monto),
            "total": float(total),
        }

    async def quitar_descuento(self, orden_id: int, user: Usuario, ip: str | None) -> dict[str, Any]:
        orden = await self._repo.lock_orden(orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})
        if orden.estado in ("completada", "cancelada", "pago_capturado"):
            raise BusinessRuleError(
                f"No se puede modificar el descuento de una orden en estado {orden.estado}",
                body={"error": True, "message": f"No se puede modificar el descuento de una orden en estado {orden.estado}"},
            )
        if not orden.descuento_tipo:
            return {"error": False, "message": "La orden no tiene descuento aplicado."}

        subtotal = Decimal(str(orden.subtotal or 0))
        if subtotal <= 0:
            subtotal = Decimal(str(orden.total or 0)) + Decimal(str(orden.descuento_monto or 0))

        self._repo.insertar_descuento(
            orden_id=orden_id,
            tipo=orden.descuento_tipo,
            valor=Decimal(str(orden.descuento_valor or 0)),
            monto=Decimal(str(orden.descuento_monto or 0)),
            subtotal_previo=subtotal,
            total_final=subtotal,
            usuario_id=user.id,
            motivo="Descuento retirado",
            estado="cancelado",
        )
        await self._repo.set_estado_orden(
            orden_id,
            orden.estado,
            {
                "descuento_tipo": None,
                "descuento_valor": None,
                "descuento_monto": Decimal("0.00"),
                "total": subtotal,
            },
        )
        self._repo.log_actividad(user.id, f"Retiró descuento de orden {orden_id}", {"orden_id": orden_id}, ip)
        await self._repo.commit()
        return {"error": False, "message": "Descuento retirado.", "total": float(subtotal)}

    async def aplicar_descuento_item(
        self, orden_id: int, item_id: int, tipo: str, valor: float, user: Usuario, ip: str | None
    ) -> dict[str, Any]:
        if tipo not in ("porcentaje", "monto"):
            raise BusinessRuleError(
                "Tipo de descuento inválido.",
                body={"error": True, "message": "Tipo de descuento inválido. Use 'porcentaje' o 'monto'."},
            )
        valor_dec = Decimal(str(valor))
        if valor_dec <= 0:
            raise BusinessRuleError(
                "El descuento debe ser mayor a cero.",
                body={"error": True, "message": "El descuento debe ser mayor a cero."},
            )
        if tipo == "porcentaje" and valor_dec > 100:
            raise BusinessRuleError(
                "El porcentaje no puede ser mayor a 100%.",
                body={"error": True, "message": "El porcentaje no puede ser mayor a 100%."},
            )

        orden = await self._repo.lock_orden(orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})
        if orden.estado in ("completada", "cancelada", "pago_capturado"):
            raise BusinessRuleError(
                f"No se puede modificar una orden en estado {orden.estado}",
                body={"error": True, "message": f"No se puede modificar una orden en estado {orden.estado}"},
            )

        item = await self._repo.get_orden_item(item_id)
        if item is None or item.orden_id != orden_id:
            raise NotFoundError("Item no encontrado", body={"error": True, "message": "Item no encontrado"})
        if item.estado in ("cancelada", "cancelado"):
            raise BusinessRuleError(
                "No se puede aplicar descuento a un item cancelado.",
                body={"error": True, "message": "No se puede aplicar descuento a un item cancelado."},
            )

        precio = Decimal(str(item.precio_unitario or item.precio_libre or 0))
        subtotal_item = precio * item.cantidad
        if subtotal_item <= 0:
            raise BusinessRuleError(
                "El item no tiene precio válido.",
                body={"error": True, "message": "El item no tiene precio válido."},
            )

        if tipo == "porcentaje":
            monto = (subtotal_item * valor_dec / Decimal("100")).quantize(Decimal("0.01"))
        else:
            if valor_dec > subtotal_item:
                raise BusinessRuleError(
                    "El descuento no puede superar el subtotal del item.",
                    body={"error": True, "message": f"El descuento no puede superar el subtotal del item (${float(subtotal_item):.2f})."},
                )
            monto = valor_dec.quantize(Decimal("0.01"))

        await self._repo.update_item_descuento(item_id, tipo, valor_dec, monto)

        # Recalcular total de la orden
        items_rows = await self._repo.items_de_orden(orden_id)
        subtotal_orden = Decimal("0.00")
        descuento_items = Decimal("0.00")
        for r in items_rows:
            if r.estado in ("cancelada", "cancelado"):
                continue
            p = Decimal(str(r.precio_unitario or r.producto_precio or r.precio_libre or 0))
            subtotal_orden += p * r.cantidad
            # Use updated monto for current item
            dm = monto if r.id == item_id else Decimal(str(r.descuento_monto or 0))
            descuento_items += dm

        nuevo_total = subtotal_orden - descuento_items - Decimal(str(orden.descuento_monto or 0))
        nuevo_total = max(nuevo_total, Decimal("0.00"))

        await self._repo.set_estado_orden(
            orden_id, orden.estado,
            {"subtotal": subtotal_orden, "total": nuevo_total},
        )
        self._repo.log_actividad(
            user.id,
            f"Aplicó descuento a item {item_id} de orden {orden_id}",
            {"orden_id": orden_id, "item_id": item_id, "tipo": tipo, "valor": float(valor_dec), "monto": float(monto)},
            ip,
        )
        await self._repo.commit()
        return {
            "error": False,
            "message": "Descuento aplicado al producto.",
            "descuento_monto": float(monto),
            "total": float(nuevo_total),
        }

    async def quitar_descuento_item(
        self, orden_id: int, item_id: int, user: Usuario, ip: str | None
    ) -> dict[str, Any]:
        orden = await self._repo.lock_orden(orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})
        if orden.estado in ("completada", "cancelada", "pago_capturado"):
            raise BusinessRuleError(
                f"No se puede modificar una orden en estado {orden.estado}",
                body={"error": True, "message": f"No se puede modificar una orden en estado {orden.estado}"},
            )

        item = await self._repo.get_orden_item(item_id)
        if item is None or item.orden_id != orden_id:
            raise NotFoundError("Item no encontrado", body={"error": True, "message": "Item no encontrado"})

        await self._repo.update_item_descuento(item_id, None, None, Decimal("0.00"))

        items_rows = await self._repo.items_de_orden(orden_id)
        subtotal_orden = Decimal("0.00")
        descuento_items = Decimal("0.00")
        for r in items_rows:
            if r.estado in ("cancelada", "cancelado"):
                continue
            p = Decimal(str(r.precio_unitario or r.producto_precio or r.precio_libre or 0))
            subtotal_orden += p * r.cantidad
            dm = Decimal("0.00") if r.id == item_id else Decimal(str(r.descuento_monto or 0))
            descuento_items += dm

        nuevo_total = subtotal_orden - descuento_items - Decimal(str(orden.descuento_monto or 0))
        nuevo_total = max(nuevo_total, Decimal("0.00"))

        await self._repo.set_estado_orden(
            orden_id, orden.estado,
            {"subtotal": subtotal_orden, "total": nuevo_total},
        )
        self._repo.log_actividad(
            user.id,
            f"Retiró descuento de item {item_id} de orden {orden_id}",
            {"orden_id": orden_id, "item_id": item_id},
            ip,
        )
        await self._repo.commit()
        return {"error": False, "message": "Descuento del producto retirado.", "total": float(nuevo_total)}

    async def listar_descuentos(self, orden_id: int) -> dict[str, Any]:
        rows = await self._repo.descuentos_de_orden(orden_id)
        return {
            "error": False,
            "descuentos": [
                {
                    "id": r.id,
                    "tipo": r.tipo,
                    "valor": float(r.valor),
                    "monto": float(r.monto),
                    "subtotal_previo": float(r.subtotal_previo),
                    "total_final": float(r.total_final),
                    "usuario_id": r.usuario_id,
                    "usuario": r.usuario_nombre,
                    "motivo": r.motivo,
                    "estado": r.estado,
                    "fecha": fmt_datetime(r.fecha),
                }
                for r in rows
            ],
        }

    async def _resolver_modificadores(
        self, producto_id: int, modificador_ids: list[int], promo_id: int | None = None
    ) -> tuple[list[dict[str, Any]], Decimal]:
        """Valida los modificadores elegidos contra el catálogo activo del producto o promoción.

        Devuelve los snapshots a guardar y el costo extra por unidad.
        """
        if not modificador_ids:
            return [], Decimal("0.00")

        if promo_id is not None:
            grupos_map = await self._repo.grupos_modificadores_por_promocion([promo_id])
            grupos = grupos_map.get(promo_id, [])
        else:
            grupos_map = await self._repo.grupos_modificadores_por_producto([producto_id])
            grupos = grupos_map.get(producto_id, [])
        mods_validos: dict[int, Any] = {}
        grupo_de_mod: dict[int, Any] = {}
        for g in grupos:
            for m in g.modificadores:
                if m.activo:
                    mods_validos[m.id] = m
                    grupo_de_mod[m.id] = g

        seleccion: list[dict[str, Any]] = []
        extra = Decimal("0.00")
        vistos: set[int] = set()
        por_grupo: dict[int, int] = {}
        for mid in modificador_ids:
            mid = int(mid)
            if mid in vistos:
                continue
            mod = mods_validos.get(mid)
            if mod is None:
                raise BusinessRuleError(
                    "Modificador no válido para el producto seleccionado.",
                    body={"error": True, "message": "Modificador no válido para el producto seleccionado."},
                )
            grupo = grupo_de_mod[mid]
            por_grupo[grupo.id] = por_grupo.get(grupo.id, 0) + 1
            if not grupo.seleccion_multiple and por_grupo[grupo.id] > 1:
                raise BusinessRuleError(
                    f"El grupo '{grupo.nombre}' solo permite una opción.",
                    body={"error": True, "message": f"El grupo '{grupo.nombre}' solo permite una opción."},
                )
            vistos.add(mid)
            precio_extra = Decimal(str(mod.precio_extra or 0))
            extra += precio_extra
            seleccion.append(
                {"modificador_id": mod.id, "nombre": mod.nombre, "precio_extra": precio_extra}
            )
        return seleccion, extra

    async def _procesar_items(self, items_input: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], Decimal]:
        items_data: list[dict[str, Any]] = []
        total = Decimal("0.00")
        for item in items_input:
            cantidad = int(item.get("cantidad", 0))
            if cantidad <= 0:
                continue
            notas = (item.get("notas") or "").strip() or None
            promo_id = item.get("promo_id")
            if promo_id:
                promo = await self._repo.get_promo(int(promo_id))
                if promo:
                    modificadores, extra_unitario = await self._resolver_modificadores(
                        0, item.get("modificadores") or [], promo_id=promo.id
                    )
                    precio = Decimal(str(promo.precio_especial or 0)) + extra_unitario
                    items_data.append(
                        {
                            "producto_id": None,
                            "promo_id": promo.id,
                            "nombre_libre": promo.titulo,
                            "precio_libre": precio,
                            "cantidad": cantidad,
                            "precio_unitario": precio,
                            "notas": notas,
                            "modificadores": modificadores,
                        }
                    )
                    total += precio * cantidad
                    continue
            producto_id = int(item.get("producto_id", 0))
            if producto_id > 0:
                prod = await self._repo.get_producto(producto_id)
                if prod and prod.habilitado:
                    modificadores, extra_unitario = await self._resolver_modificadores(
                        prod.id, item.get("modificadores") or []
                    )
                    # El precio unitario almacenado incluye el costo de los extras
                    # para que precuenta/división/cancelación sigan cuadrando.
                    precio = Decimal(str(prod.precio)) + extra_unitario
                    items_data.append(
                        {
                            "producto_id": prod.id,
                            "promo_id": None,
                            "nombre_libre": None,
                            "precio_libre": None,
                            "cantidad": cantidad,
                            "precio_unitario": precio,
                            "notas": notas,
                            "modificadores": modificadores,
                        }
                    )
                    total += precio * cantidad
        return items_data, total
