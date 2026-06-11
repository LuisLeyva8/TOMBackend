import re
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.serialization import fmt_datetime
from app.core.timeutils import now_mx
from app.domain.exceptions import BusinessRuleError, ForbiddenError, NotFoundError
from app.domain.roles import Rol
from app.models import Orden, OrdenItem, Usuario
from app.repositories.ordenes_repository import ESTADOS_ACTIVOS, OrdenesRepository


def _orden_dict(row: Any, items_count: int = 0) -> dict[str, Any]:
    return {
        "id": int(row.id),
        "mesa": row.mesa,
        "estado": row.estado,
        "total": float(row.total),
        "fecha": fmt_datetime(row.fecha),
        "comentarios": row.comentarios,
        "mesero_id": row.mesero_id,
        "mesero_usuario": getattr(row, "mesero_usuario", None),
        "items_count": items_count,
    }


def _orden_model_dict(orden: Orden, items: list[Any]) -> dict[str, Any]:
    mesero = orden.mesero
    return {
        "id": orden.id,
        "mesa": orden.mesa,
        "estado": orden.estado,
        "total": float(orden.total),
        "subtotal": float(orden.subtotal or orden.total),
        "propina_monto": float(orden.propina_monto or 0),
        "propina_porcentaje": orden.propina_porcentaje,
        "pagos_detalle": orden.pagos_detalle,
        "metodo_pago": orden.metodo_pago,
        "comentarios": orden.comentarios,
        "fecha": fmt_datetime(orden.fecha),
        "fecha_completado": fmt_datetime(orden.fecha_completado),
        "mesero_id": orden.mesero_id,
        "mesero_usuario": mesero.usuario if mesero else None,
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
        productos = [
            {
                "id": r.id,
                "nombre": r.nombre,
                "descripcion": r.descripcion,
                "precio": float(r.precio),
                "categoria": r.categoria,
                "imagen_path": r.imagen,
                "habilitado": r.habilitado,
            }
            for r in rows
        ]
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
                    "item_estado": r.estado,
                    "notas": r.notas,
                    "motivo_rechazo": r.motivo_rechazo,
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
        return {"error": False, "message": "Orden cancelada correctamente"}

    async def cancelar_item(
        self, orden_id: int, producto_id: int, cantidad: int, motivo: str, comentarios: str | None, user_id: int, ip: str | None
    ) -> dict[str, Any]:
        nuevo_total = await self._repo.cancelar_item_activo(orden_id, producto_id, cantidad, motivo, comentarios, user_id)
        await self._repo.commit()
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
        return {"error": False, "message": "Orden completada y mesa liberada"}

    async def generar_precuenta(self, orden_id: int) -> dict[str, Any]:
        orden = await self._repo.get_orden_con_items(orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})
        items_rows = await self._repo.items_de_orden(orden_id)

        items_arr: list[dict[str, Any]] = []
        subtotal = Decimal("0.00")
        for r in items_rows:
            if r.estado == "cancelada":
                continue
            precio = Decimal(str(r.precio_unitario or r.producto_precio or r.precio_libre or 0))
            subtotal += precio * r.cantidad
            items_arr.append(
                {
                    "cantidad": r.cantidad,
                    "nombre_producto": r.nombre_libre or r.producto_nombre or "Producto",
                    "precio": float(precio),
                }
            )

        await self._repo.set_estado_orden(orden_id, "precuenta", {"total": subtotal})
        await self._repo.commit()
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
                "total": float(subtotal),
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

        subtotal = float(orden.subtotal or orden.total)
        total_esperado = subtotal + propina_monto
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

        metodo_principal = max(metodos_resumen, key=lambda k: metodos_resumen[k]) if metodos_resumen else "Efectivo"

        await self._repo.upsert_facturacion(orden_id, metodo_principal.lower())
        await self._repo.insertar_historial(orden, metodos_resumen, metodo_principal)
        await self._repo.set_estado_orden(
            orden_id, "completada", {"fecha_completado": now_mx(), "metodo_pago": metodo_principal.lower()}
        )
        dinamica = await self._repo.get_tipo_asignacion() == "dinamica"
        await self._repo.liberar_mesa(orden.mesa, dinamica)
        await self._repo.commit()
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
            return {"error": False, "message": "Producto entregado. Orden completa entregada.", "orden_entregada": True}
        await self._repo.commit()
        return {"error": False, "message": "Producto marcado como entregado.", "orden_entregada": False}

    async def entregar_todo(self, orden_id: int) -> dict[str, Any]:
        await self._repo.marcar_listos_como_entregados(orden_id)
        pendientes = await self._repo.contar_items_pendientes(orden_id)
        if pendientes == 0:
            await self._repo.set_estado_orden(orden_id, "entregado")
        await self._repo.commit()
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

    async def _procesar_items(self, items_input: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], Decimal]:
        items_data: list[dict[str, Any]] = []
        total = Decimal("0.00")
        for item in items_input:
            cantidad = int(item.get("cantidad", 0))
            if cantidad <= 0:
                continue
            promo_id = item.get("promo_id")
            if promo_id:
                promo = await self._repo.get_promo(int(promo_id))
                if promo:
                    precio = Decimal(str(promo.precio_especial or 0))
                    items_data.append(
                        {
                            "producto_id": None,
                            "promo_id": promo.id,
                            "nombre_libre": promo.titulo,
                            "precio_libre": precio,
                            "cantidad": cantidad,
                            "precio_unitario": precio,
                        }
                    )
                    total += precio * cantidad
                    continue
            producto_id = int(item.get("producto_id", 0))
            if producto_id > 0:
                prod = await self._repo.get_producto(producto_id)
                if prod and prod.habilitado:
                    precio = Decimal(str(prod.precio))
                    items_data.append(
                        {
                            "producto_id": prod.id,
                            "promo_id": None,
                            "nombre_libre": None,
                            "precio_libre": None,
                            "cantidad": cantidad,
                            "precio_unitario": precio,
                        }
                    )
                    total += precio * cantidad
        return items_data, total
