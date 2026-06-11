import re
import secrets
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import verify_password
from app.core.serialization import fmt_date, fmt_datetime
from app.core.timeutils import now_mx, today_mx
from app.domain.exceptions import ForbiddenError, NotFoundError, UnauthorizedError
from app.domain.roles import Rol
from app.models import Facturacion, Usuario
from app.repositories.caja_repository import CajaRepository
from app.schemas.caja import GuardarFacturacionRequest

# Mapeo de claves SAT de forma de pago a etiqueta legible (igual al PHP).
_SAT_MAP = {
    "01": "Efectivo",
    "04": "Tarjeta",
    "03": "Transferencia",
    "02": "Cheque",
    "05": "Monedero",
    "28": "Tarjeta Débito",
    "99": "Otro",
}

_CANCELACION_RE = re.compile(r"\[Cancelada\] Motivo:\s*([^|]+)\|(.*)$", re.S)


def _dec_str(value: Decimal | None) -> str | None:
    """PDO/MySQL devuelve DECIMAL como string; se preserva ese formato."""
    if value is None:
        return None
    return format(Decimal(str(value)), ".2f")


class CajaService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = CajaRepository(session)

    @staticmethod
    def _es_admin(user: Usuario) -> bool:
        return user.categoria_id == Rol.ADMIN

    def _validar_rol(self, user: Usuario) -> None:
        if user.categoria_id not in (Rol.ADMIN, Rol.CAJERO):
            raise ForbiddenError("Sin permiso", body={"error": True, "message": "Sin permiso"})

    async def abrir_caja(self, user: Usuario, monto_inicial: float, ip: str | None) -> dict[str, Any]:
        self._validar_rol(user)
        ultima_id = await self._repo.max_orden_id()
        apertura = now_mx().strftime("%Y-%m-%d %H:%M:%S")
        self._repo.log_actividad(user.id, "Abrió caja", {"monto_inicial": monto_inicial}, ip)
        await self._repo.commit()
        return {
            "error": False,
            "monto_inicial": monto_inicial,
            "caja_apertura": apertura,
            "caja_orden_inicio": ultima_id,
        }

    async def get_data(
        self,
        user: Usuario,
        *,
        fecha: str | None,
        mesa: str,
        mesero_id: str,
        orden_id: int,
        limit: int,
        page: int,
        limit_cancel: int,
        page_cancel: int,
        limit_cortes: int,
        page_cortes: int,
    ) -> dict[str, Any]:
        self._validar_rol(user)
        es_admin = self._es_admin(user)
        filtro_fecha = fecha if fecha is not None else today_mx().isoformat()

        mesero_filtro: int | None = None
        if es_admin and mesero_id:
            try:
                mesero_filtro = int(mesero_id)
            except ValueError:
                mesero_filtro = -1

        rows, total_registros = await self._repo.ordenes_pagadas(
            orden_id=orden_id, fecha=filtro_fecha, mesa=mesa, mesero_id=mesero_filtro,
            limit=limit, page=page,
        )
        ordenes = [
            {
                "orden_id": int(r.orden_id),
                "mesa": r.mesa,
                "fecha": fmt_datetime(r.fecha),
                "mesero_usuario": r.mesero_usuario,
                "total": float(r.total),
                "estado": r.estado,
                "metodo_pago": r.metodo_pago,
            }
            for r in rows
        ]

        canceladas_rows, total_cancel = await self._repo.ordenes_canceladas(
            fecha=filtro_fecha, limit=limit_cancel, page=page_cancel
        )
        ordenes_canceladas = []
        for r in canceladas_rows:
            comentarios_raw = r.comentarios or ""
            motivo = "Sin motivo"
            comentarios_cancel = comentarios_raw
            match = _CANCELACION_RE.search(comentarios_raw)
            if match:
                motivo = match.group(1).strip()
                comentarios_cancel = match.group(2).strip()
            ordenes_canceladas.append(
                {
                    "orden_id": int(r.orden_id),
                    "mesa": r.mesa,
                    "fecha": fmt_datetime(r.fecha),
                    "mesero_usuario": r.mesero_usuario,
                    "motivo_cancelacion": motivo,
                    "comentarios_cancelacion": comentarios_cancel,
                    "total": float(r.total),
                }
            )

        try:
            fecha_cortes: date | None = date.fromisoformat(filtro_fecha)
        except ValueError:
            fecha_cortes = None
        cortes_items, total_cortes = await self._repo.cortes_del_dia(
            fecha=fecha_cortes, limit=limit_cortes, page=page_cortes
        )
        cortes = [
            {
                "id": int(c.id),
                "tipo": c.tipo.upper(),
                "hora_corte": fmt_datetime(c.hora_corte),
                "usuario": c.usuario,
                "monto_total": float(c.monto_total),
                "ordenes": int(c.ordenes),
                "detalles": c.detalles if c.detalles else [],
            }
            for c in cortes_items
        ]

        fechas = [v if isinstance(v, str) else fmt_date(v) for v in await self._repo.fechas_con_ordenes()]

        meseros: list[dict[str, Any]] = []
        if es_admin:
            meseros = [
                {"id": m.id, "usuario": m.usuario} for m in await self._repo.meseros_con_ordenes()
            ]

        ventas, efectivo, tarjeta = await self._repo.totales_pagadas(
            orden_id=orden_id, fecha=filtro_fecha, mesa=mesa, mesero_id=mesero_filtro
        )
        totales = {
            "ventas": ventas,
            "efectivo": efectivo,
            "tarjeta": tarjeta,
            "otros": ventas - efectivo - tarjeta,
        }

        return {
            "error": False,
            "ordenes": ordenes,
            "total_ordenes": total_registros,
            "ordenes_canceladas": ordenes_canceladas,
            "total_canceladas": total_cancel,
            "cortes": cortes,
            "total_cortes": total_cortes,
            "fechas": fechas,
            "meseros": meseros,
            "es_admin": es_admin,
            "totales": totales,
        }

    async def generar_corte(
        self,
        user: Usuario,
        *,
        tipo: str,
        fecha: str | None,
        orden_inicio: int,
        ip: str | None,
    ) -> dict[str, Any]:
        self._validar_rol(user)

        if tipo not in ("x", "z", "total"):
            # El PHP devuelve 200 con error=true para tipo inválido.
            return {"error": True, "message": "Tipo de corte inválido"}

        fecha_corte = fecha if fecha is not None else today_mx().isoformat()
        rows = await self._repo.ordenes_para_corte(
            fecha_corte=fecha_corte, orden_inicio=orden_inicio, por_fecha=(tipo == "total")
        )
        metodos_map = await self._repo.metodos_pago_por_orden([r.id for r in rows])

        lineas: list[str] = []
        total_ordenes_caja = 0
        monto_total_caja = 0.0
        total_canceladas = 0.0
        contador_canceladas = 0
        totales_pago = {"efectivo": 0.0, "tarjeta": 0.0, "otro": 0.0}

        for row in rows:
            fecha_fmt = row.fecha.strftime("%d/%m/%Y %H:%M")
            total = float(row.total)
            metodos_arr = [m.strip() for m in metodos_map.get(row.id, []) if m and m.strip()]
            labels = [
                _SAT_MAP.get(m) or _SAT_MAP.get(m.upper()) or (m[:1].upper() + m[1:])
                for m in metodos_arr
            ]
            metodo_pago_show = ", ".join(dict.fromkeys(labels)) if labels else "-"

            if row.estado.lower() in ("cancelado", "cancelada"):
                motivo = row.motivo_cancelacion if row.motivo_cancelacion else "Sin motivo"
                lineas.append(
                    f"Mesa {row.mesa} | {fecha_fmt} | {row.mesero} | CANCELADA | "
                    f"Motivo: {motivo} | ${total:,.2f}"
                )
                total_canceladas += total
                contador_canceladas += 1
            else:
                lineas.append(
                    f"Mesa {row.mesa} | {fecha_fmt} | {row.mesero} | {metodo_pago_show} | ${total:,.2f}"
                )
                total_ordenes_caja += 1
                monto_total_caja += total
                for m in metodos_arr:
                    if m == "01" or m.lower() == "efectivo":
                        totales_pago["efectivo"] += total
                    elif m == "04" or m.lower() == "tarjeta":
                        totales_pago["tarjeta"] += total
                    else:
                        totales_pago["otro"] += total

        corte_id = 0
        if total_ordenes_caja > 0 or contador_canceladas > 0:
            try:
                fecha_corte_db = date.fromisoformat(fecha_corte)
            except ValueError:
                fecha_corte_db = today_mx()
            corte = await self._repo.insertar_corte(
                tipo=tipo,
                fecha_corte=fecha_corte_db,
                usuario=user.usuario or "Sistema",
                monto_total=monto_total_caja,
                ordenes=total_ordenes_caja,
                detalles=lineas,
            )
            corte_id = corte.id
            self._repo.log_actividad(
                user.id, f"Generó corte {tipo}", {"corte_id": corte_id, "monto": monto_total_caja}, ip
            )
            await self._repo.commit()

        return {
            "error": False,
            "tipo": tipo.upper(),
            "corte_id": corte_id,
            "lineas": lineas,
            "total_ordenes": total_ordenes_caja,
            "monto_total": monto_total_caja,
            "totales_pago": {
                "efectivo": totales_pago["efectivo"],
                "tarjeta": totales_pago["tarjeta"],
                "otro": totales_pago["otro"],
            },
            "canceladas": contador_canceladas,
            "total_canceladas": total_canceladas,
            "fecha_hora_corte": now_mx().strftime("%d/%m/%Y %H:%M:%S"),
            "cerrar_sesion": tipo == "z",
        }

    async def corte_detalle(self, user: Usuario, corte_id: int) -> dict[str, Any]:
        self._validar_rol(user)
        corte = await self._repo.get_corte(corte_id)
        if corte is None:
            raise NotFoundError(
                "Corte no encontrado", body={"error": True, "message": "Corte no encontrado"}
            )
        return {
            "error": False,
            "id": int(corte.id),
            "tipo": corte.tipo.upper(),
            "fecha_corte": fmt_date(corte.fecha_corte),
            "hora_corte": fmt_datetime(corte.hora_corte),
            "usuario": corte.usuario,
            "monto_total": float(corte.monto_total),
            "ordenes": int(corte.ordenes),
            "detalles": corte.detalles if corte.detalles else [],
        }

    @staticmethod
    def _factura_dict(f: Facturacion) -> dict[str, Any]:
        return {
            "id": f.id,
            "orden_id": f.orden_id,
            "nombre_cliente": f.nombre_cliente,
            "rfc": f.rfc,
            "direccion": f.direccion,
            "email": f.email,
            "regimen_fiscal": f.regimen_fiscal,
            "metodo_pago": f.metodo_pago,
            "uso_cfdi": f.uso_cfdi,
            "estado": f.estado,
            "qr_enabled": f.qr_enabled,
            "token": f.token,
            "fecha_creacion": fmt_datetime(f.fecha_creacion),
            "fecha_actualizacion": fmt_datetime(f.fecha_actualizacion),
        }

    async def get_facturacion(self, orden_id: int | None, token: str | None) -> dict[str, Any]:
        if token:
            row = await self._repo.factura_por_token(token)
            if row is not None:
                factura: Facturacion = row[0]
                datos = self._factura_dict(factura)
                datos.update(
                    {
                        "mesa": row.mesa,
                        "orden_estado": row.orden_estado,
                        "orden_total": _dec_str(row.orden_total),
                        "orden_fecha": fmt_datetime(row.orden_fecha),
                        "mesero_nombre": row.mesero_nombre,
                    }
                )
                items = []
                for item_row in await self._repo.items_con_producto(factura.orden_id):
                    item = item_row[0]
                    items.append(
                        {
                            "id": item.id,
                            "orden_id": item.orden_id,
                            "producto_id": item.producto_id,
                            "promo_id": item.promo_id,
                            "cantidad": item.cantidad,
                            "precio_unitario": _dec_str(item.precio_unitario),
                            "nombre_libre": item.nombre_libre,
                            "precio_libre": _dec_str(item.precio_libre),
                            "notas": item.notas,
                            "estado": item.estado,
                            "motivo_rechazo": item.motivo_rechazo,
                            "producto_nombre": item_row.producto_nombre,
                            "producto_precio": _dec_str(item_row.producto_precio),
                        }
                    )
                datos["items"] = items
                return {"success": True, "datos": datos, "history": []}

        if orden_id:
            todas = await self._repo.facturas_de_orden(orden_id)
            activa = next((f for f in todas if f.estado == "activo"), None)
            return {
                "success": True,
                "datos": self._factura_dict(activa) if activa else None,
                "history": [self._factura_dict(f) for f in todas],
            }

        raise NotFoundError(
            "No hay datos de facturación",
            body={"success": False, "message": "No hay datos de facturación"},
        )

    async def guardar_facturacion(self, body: GuardarFacturacionRequest) -> dict[str, Any]:
        token = secrets.token_hex(16)
        ahora = now_mx()
        valores: dict[str, Any] = {
            "orden_id": body.orden_id,
            "nombre_cliente": body.nombre_cliente,
            "rfc": body.rfc,
            "direccion": body.direccion,
            "email": body.email,
            "regimen_fiscal": body.regimen_fiscal,
            "metodo_pago": body.metodo_pago,
            "uso_cfdi": body.uso_cfdi,
            "qr_enabled": body.qr_enabled,
            "fecha_actualizacion": ahora,
            "estado": "activo",
            "token": token,
        }

        # PHP compara estrictamente contra el string 'true'.
        if body.re_generar == "true":
            await self._repo.descartar_facturas_activas(body.orden_id)
            self._repo.agregar_factura(Facturacion(**valores, fecha_creacion=ahora))
        else:
            activa = await self._repo.factura_activa(body.orden_id)
            if activa is not None:
                token = activa.token
                valores["token"] = token
                await self._repo.actualizar_factura(activa.id, valores)
            else:
                self._repo.agregar_factura(Facturacion(**valores, fecha_creacion=ahora))

        await self._repo.commit()
        return {"success": True, "token": token, "message": "Factura procesada correctamente"}

    async def toggle_qr(self, factura_id: int, enabled: Any) -> dict[str, Any]:
        await self._repo.set_qr(factura_id, 1 if enabled else 0)
        await self._repo.commit()
        return {"success": True, "message": "QR actualizado"}

    async def revalidar_admin(self, usuario: str | None, password: str | None) -> dict[str, Any]:
        admin = await self._repo.admin_por_usuario(usuario or "")
        if admin is not None and password is not None and verify_password(password, admin.password):
            return {"success": True}
        raise UnauthorizedError(
            "Credenciales administrativas incorrectas",
            body={"success": False, "message": "Credenciales administrativas incorrectas"},
        )
