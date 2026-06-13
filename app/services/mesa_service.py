import asyncio
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import manager
from app.domain.exceptions import BusinessRuleError, DomainError
from app.models import Usuario
from app.repositories.mesas_repository import MesasRepository

ESTADOS_MESA_VALIDOS = ["libre", "ocupada", "reservada", "mantenimiento"]


def _error_negocio(mensaje: str) -> BusinessRuleError:
    return BusinessRuleError(mensaje, body={"error": True, "message": mensaje})


def _error_validacion(campo: str, mensaje: str) -> DomainError:
    return DomainError(mensaje, status_code=422, body={"message": mensaje, "errors": {campo: [mensaje]}})


class MesaService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = MesasRepository(session)

    async def index(self, estado: str | None) -> dict[str, Any]:
        filtro = estado if estado and estado != "todos" else None
        rows = await self._repo.list_mesas(filtro)
        mesas = []
        for r in rows:
            mesas.append(
                {
                    "id": r.id,
                    "numero": r.numero,
                    "capacidad": r.capacidad,
                    "estado": r.estado,
                    "mesero_id": r.mesero_id,
                    "qr_token": r.qr_token,
                    "mesa_padre_id": r.mesa_padre_id,
                    "mesero_nombre": r.mesero_nombre,
                    "mesero_apellido": r.mesero_apellido,
                    "num_ordenes": r.num_ordenes,
                    "mesero_nombre_completo": (
                        f"{r.mesero_nombre} {r.mesero_apellido or ''}".strip()
                        if r.mesero_nombre is not None
                        else None
                    ),
                }
            )

        estados = await self._repo.estados_de_todas()
        stats = {
            "libre": sum(1 for e in estados if e == "libre"),
            "ocupada": sum(1 for e in estados if e == "ocupada"),
            "reservada": sum(1 for e in estados if e == "reservada"),
            "mantenimiento": sum(1 for e in estados if e == "mantenimiento"),
            "total": len(estados),
        }
        return {"error": False, "mesas": mesas, "stats": stats}

    async def crear(self, numero: int, capacidad: int) -> dict[str, Any]:
        if numero < 1:
            raise _error_validacion("numero", "The numero field must be at least 1.")
        if await self._repo.numero_existe(numero):
            raise _error_validacion("numero", "The numero has already been taken.")
        if capacidad < 1:
            raise _error_validacion("capacidad", "The capacidad field must be at least 1.")

        mesa_id = await self._repo.crear_mesa(numero, capacidad)
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Mesa creada correctamente.", "id": mesa_id}

    async def actualizar_estado(
        self, mesa_id: int, estado: str, user_id: int, ip: str | None
    ) -> dict[str, Any]:
        if estado not in ESTADOS_MESA_VALIDOS:
            raise _error_validacion("estado", "The selected estado is invalid.")

        valores: dict[str, Any] = {"estado": estado}
        if estado == "libre":
            valores["mesero_id"] = None
            valores["mesa_padre_id"] = None
            mesa = await self._repo.get_mesa(mesa_id)
            if mesa:
                await self._repo.liberar_hijas(mesa_id)
                await self._repo.cancelar_ordenes_activas(str(mesa.numero))

        await self._repo.actualizar_mesa(mesa_id, valores)
        self._repo.log_actividad(
            user_id, f"Actualizó estado de mesa {mesa_id} a {estado}", {"estado": estado}, ip
        )
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Estado de mesa actualizado."}

    async def eliminar(self, mesa_id: int) -> dict[str, Any]:
        await self._repo.eliminar_mesa(mesa_id)
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Mesa eliminada correctamente."}

    async def actualizar_propiedades(
        self, mesa_id: int, numero: int | None, capacidad: int | None
    ) -> dict[str, Any]:
        mesa = await self._repo.get_mesa(mesa_id)
        if not mesa:
            raise _error_negocio("Mesa no encontrada.")
        valores: dict[str, Any] = {}
        if numero is not None:
            if numero < 1:
                raise _error_validacion("numero", "El número debe ser mayor a 0.")
            if await self._repo.numero_existe_para_otro(numero, mesa_id):
                raise _error_validacion("numero", "Ya existe una mesa con ese número.")
            valores["numero"] = numero
        if capacidad is not None:
            if capacidad < 1:
                raise _error_validacion("capacidad", "La capacidad debe ser mayor a 0.")
            valores["capacidad"] = capacidad
        if valores:
            await self._repo.actualizar_mesa(mesa_id, valores)
            await self._repo.commit()
            asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Mesa actualizada."}

    async def asignar_mesero(self, mesa_id: int, mesero_id: int | None) -> dict[str, Any]:
        if mesero_id is not None and not await self._repo.usuario_existe(mesero_id):
            raise _error_validacion("mesero_id", "The selected mesero id is invalid.")

        await self._repo.actualizar_mesa(mesa_id, {"mesero_id": mesero_id})
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Mesa asignada correctamente."}

    async def reasignar_mesero(self, mesa_id: int, mesero_id: int) -> dict[str, Any]:
        if not await self._repo.usuario_existe(mesero_id):
            raise _error_validacion("mesero_id", "The selected mesero id is invalid.")

        await self._repo.actualizar_mesa(mesa_id, {"mesero_id": mesero_id})
        mesa = await self._repo.get_mesa(mesa_id)
        if mesa:
            await self._repo.transferir_ordenes_activas(str(mesa.numero), mesero_id)
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Mesa reasignada y órdenes transferidas correctamente."}

    async def disponibles(self, user: Usuario) -> dict[str, Any]:
        dinamica = await self._repo.get_tipo_asignacion() == "dinamica"
        mesas = await self._repo.listar_disponibles(dinamica, user.id)
        return {
            "error": False,
            "mesas": [
                {
                    "id": m.id,
                    "numero": m.numero,
                    "capacidad": m.capacidad,
                    "estado": m.estado,
                    "mesero_id": m.mesero_id,
                    "mesa_padre_id": m.mesa_padre_id,
                    "qr_token": m.qr_token,
                }
                for m in mesas
            ],
        }

    async def abrir_mesa(
        self, mesa_ids: list[int], personas: int, user: Usuario, ip: str | None
    ) -> dict[str, Any]:
        if not mesa_ids:
            raise _error_validacion("mesa_ids", "The mesa ids field is required.")
        existentes = await self._repo.ids_existentes(mesa_ids)
        for i, mid in enumerate(mesa_ids):
            if mid not in existentes:
                raise _error_validacion(
                    f"mesa_ids.{i}", f"The selected mesa ids.{i} is invalid."
                )
        if personas < 1:
            raise _error_validacion("personas", "The personas field must be at least 1.")

        mesero_id = user.id
        mesas = await self._repo.lock_mesas(mesa_ids)

        if len(mesas) != len(mesa_ids):
            raise _error_negocio("Algunas mesas no existen.")

        for mesa in mesas:
            if mesa.estado != "libre":
                raise _error_negocio(
                    f"La mesa {mesa.numero} ya no está disponible. Fue tomada por otro mesero."
                )
            if mesa.mesero_id is not None and mesa.mesero_id != mesero_id:
                raise _error_negocio(f"La mesa {mesa.numero} ya está asignada a otro mesero.")

        primary = next(m for m in mesas if m.id == mesa_ids[0])
        primary_id, primary_numero = primary.id, primary.numero

        await self._repo.ocupar_mesas(mesa_ids, mesero_id)
        if len(mesa_ids) > 1:
            await self._repo.asignar_padre(mesa_ids[1:], primary_id)

        orden_existente = await self._repo.orden_activa_hoy(str(primary_numero))
        if orden_existente:
            orden_id = orden_existente.id
        else:
            orden_id = await self._repo.crear_orden_inicial(
                mesero_id, str(primary_numero), primary_id, personas
            )

        await self._repo.commit()
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        await self._log(
            mesero_id,
            f"Abrió mesa {primary_numero}",
            {"mesa": primary_numero, "mesa_id": primary_id},
            ip,
        )

        return {
            "error": False,
            "message": "Mesa(s) asignada(s) correctamente.",
            "orden_id": orden_id,
            "mesa_numero": str(primary_numero),
        }

    async def cambiar_mesa(
        self,
        mesa_actual_id: int,
        nueva_mesa_id: int | None,
        nuevas_mesas_ids: list[int] | None,
        user: Usuario | None = None,
        ip: str | None = None,
    ) -> dict[str, Any]:
        if await self._repo.get_mesa(mesa_actual_id) is None:
            raise _error_validacion("mesa_actual_id", "The selected mesa actual id is invalid.")
        if nueva_mesa_id is not None and await self._repo.get_mesa(nueva_mesa_id) is None:
            raise _error_validacion("nueva_mesa_id", "The selected nueva mesa id is invalid.")
        if nuevas_mesas_ids:
            existentes = await self._repo.ids_existentes(nuevas_mesas_ids)
            for i, nid in enumerate(nuevas_mesas_ids):
                if nid not in existentes:
                    raise _error_validacion(
                        f"nuevas_mesas_ids.{i}", f"The selected nuevas mesas ids.{i} is invalid."
                    )

        mesa_actual = await self._repo.lock_mesa(mesa_actual_id)
        if mesa_actual is None:
            raise _error_validacion("mesa_actual_id", "The selected mesa actual id is invalid.")
        actual_id, actual_numero, actual_mesero_id = (
            mesa_actual.id,
            mesa_actual.numero,
            mesa_actual.mesero_id,
        )

        if not nuevas_mesas_ids and nueva_mesa_id:
            nuevas_mesas_ids = [nueva_mesa_id]
        if not nuevas_mesas_ids:
            raise _error_negocio("Debe especificar al menos una mesa de destino.")

        primary_nueva_id = nuevas_mesas_ids[0]
        nuevas_mesas = await self._repo.lock_mesas(nuevas_mesas_ids)

        for nm in nuevas_mesas:
            if nm.estado != "libre":
                raise _error_negocio(f"La mesa destino {nm.numero} no está libre.")

        primary_nueva = next(m for m in nuevas_mesas if m.id == primary_nueva_id)
        primary_nueva_numero = primary_nueva.numero

        orden = await self._repo.orden_activa(str(actual_numero))
        if orden:
            await self._repo.mover_orden(orden.id, str(primary_nueva_numero), primary_nueva_id)

        dinamica = await self._repo.get_tipo_asignacion() == "dinamica"
        if dinamica:
            # En modo dinámico el mesero es temporal: se limpia al liberar y la
            # nueva mesa hereda el mesero de la mesa origen.
            await self._repo.liberar_grupo(actual_id, limpiar_mesero=True)
            await self._repo.ocupar_mesas(nuevas_mesas_ids, actual_mesero_id)
        else:
            # En modo estático el mesero_id lo asignó el admin: no se toca.
            await self._repo.liberar_grupo(actual_id, limpiar_mesero=False)
            await self._repo.ocupar_mesas_estatica(nuevas_mesas_ids)

        if len(nuevas_mesas_ids) > 1:
            await self._repo.asignar_padre(nuevas_mesas_ids[1:], primary_nueva_id)

        if user is not None:
            tipo = "cambio_grupo" if len(nuevas_mesas_ids) > 1 else "cambio_simple"
            self._repo.insertar_movimiento_mesa(
                orden_id=orden.id if orden else None,
                mesa_origen=str(actual_numero),
                mesa_destino=str(primary_nueva_numero),
                tipo=tipo,
                usuario_id=user.id,
                detalles={"nuevas_mesas_ids": nuevas_mesas_ids},
            )
            self._repo.log_actividad(
                user.id,
                f"Cambió mesa {actual_numero} a mesa {primary_nueva_numero}",
                {"mesa_origen": actual_numero, "mesa_destino": primary_nueva_numero},
                ip,
            )

        await self._repo.commit()
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": "Cambio de mesa realizado con éxito."}

    async def fusionar_mesas(
        self, mesa_origen_id: int, mesa_destino_id: int, user: Usuario, ip: str | None
    ) -> dict[str, Any]:
        """Fusiona la mesa/agrupación origen con la agrupación de la mesa destino.

        Los platillos de la orden origen pasan a la orden destino y las mesas
        físicas de la agrupación origen quedan como hijas de la mesa principal
        destino.
        """
        origen = await self._repo.lock_mesa(mesa_origen_id)
        destino = await self._repo.lock_mesa(mesa_destino_id)
        if origen is None:
            raise _error_validacion("mesa_origen_id", "The selected mesa origen id is invalid.")
        if destino is None:
            raise _error_validacion("mesa_destino_id", "The selected mesa destino id is invalid.")

        # Trabajar siempre con las mesas principales de cada agrupación.
        if origen.mesa_padre_id:
            origen = await self._repo.lock_mesa(origen.mesa_padre_id) or origen
        if destino.mesa_padre_id:
            destino = await self._repo.lock_mesa(destino.mesa_padre_id) or destino

        if origen.id == destino.id:
            raise _error_negocio("La mesa origen y destino pertenecen a la misma agrupación.")
        if destino.estado != "ocupada":
            raise _error_negocio("La mesa destino no está ocupada; usa cambio de mesa.")

        orden_origen = await self._repo.orden_activa(str(origen.numero))
        orden_destino = await self._repo.orden_activa(str(destino.numero))
        if orden_destino is None:
            raise _error_negocio("La mesa destino no tiene una orden activa.")

        estados_bloqueados = ("por_pagar", "precuenta", "pago_capturado", "completada", "cancelada")
        for orden in (orden_origen, orden_destino):
            if orden is not None and orden.estado in estados_bloqueados:
                raise _error_negocio(
                    f"No se puede fusionar: la orden de la mesa {orden.mesa} está en estado {orden.estado}."
                )

        total_migrado = Decimal("0.00")
        if orden_origen is not None:
            if (orden_origen.descuento_monto or 0) or (orden_destino.descuento_monto or 0):
                raise _error_negocio(
                    "Una de las órdenes tiene descuento aplicado. Retíralo antes de fusionar."
                )
            await self._repo.reasignar_items_de_orden(orden_origen.id, orden_destino.id)
            total_migrado = Decimal(str(orden_origen.total or 0))
            comentario_origen = (orden_origen.comentarios or "").strip()
            comentarios_dest = (orden_destino.comentarios or "").strip()
            if comentario_origen:
                comentarios_dest = (comentarios_dest + "\n" + comentario_origen).strip()
            await self._repo.actualizar_orden(
                orden_destino.id,
                {
                    "total": Decimal(str(orden_destino.total or 0)) + total_migrado,
                    "comentarios": comentarios_dest or None,
                },
            )
            await self._repo.actualizar_orden(
                orden_origen.id,
                {
                    "estado": "cancelada",
                    "total": Decimal("0.00"),
                    "comentarios": f"[Fusionada con la orden {orden_destino.id} (mesa {destino.numero})]",
                },
            )

        # La agrupación origen completa pasa a colgar de la mesa principal destino.
        hijas_origen = await self._repo.mesas_hijas(origen.id)
        ids_grupo_origen = [origen.id] + [h.id for h in hijas_origen]
        await self._repo.ocupar_mesas(ids_grupo_origen, destino.mesero_id)
        await self._repo.asignar_padre(ids_grupo_origen, destino.id)

        self._repo.insertar_movimiento_mesa(
            orden_id=orden_destino.id,
            mesa_origen=str(origen.numero),
            mesa_destino=str(destino.numero),
            tipo="fusion",
            usuario_id=user.id,
            detalles={
                "orden_origen_id": orden_origen.id if orden_origen else None,
                "mesas_origen_ids": ids_grupo_origen,
                "total_migrado": float(total_migrado),
            },
        )
        self._repo.log_actividad(
            user.id,
            f"Fusionó mesa {origen.numero} con mesa {destino.numero}",
            {"mesa_origen": origen.numero, "mesa_destino": destino.numero},
            ip,
        )
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {
            "error": False,
            "message": f"Mesa {origen.numero} fusionada con la mesa {destino.numero}.",
            "orden_destino_id": orden_destino.id,
        }

    async def separar_mesa(self, mesa_id: int, user: Usuario, ip: str | None) -> dict[str, Any]:
        """Separa una mesa hija de su agrupación y la deja libre.

        La orden activa permanece en la mesa principal; para repartir platillos
        a la mesa separada se usa el endpoint de mover items.
        """
        mesa = await self._repo.lock_mesa(mesa_id)
        if mesa is None:
            raise _error_validacion("mesa_id", "The selected mesa id is invalid.")
        if mesa.mesa_padre_id is None:
            raise _error_negocio("La mesa no forma parte de una agrupación.")

        padre = await self._repo.get_mesa(mesa.mesa_padre_id)
        dinamica = await self._repo.get_tipo_asignacion() == "dinamica"
        valores: dict[str, Any] = {"estado": "libre", "mesa_padre_id": None}
        if dinamica:
            valores["mesero_id"] = None
        await self._repo.actualizar_mesa(mesa_id, valores)

        self._repo.insertar_movimiento_mesa(
            orden_id=None,
            mesa_origen=str(padre.numero) if padre else "",
            mesa_destino=str(mesa.numero),
            tipo="separacion",
            usuario_id=user.id,
            detalles={"mesa_id": mesa_id, "mesa_padre_id": mesa.mesa_padre_id},
        )
        self._repo.log_actividad(
            user.id,
            f"Separó mesa {mesa.numero} de la agrupación de mesa {padre.numero if padre else '?'}",
            {"mesa_id": mesa_id},
            ip,
        )
        await self._repo.commit()
        asyncio.create_task(manager.broadcast("mesas", {"type": "mesa_update"}))
        return {"error": False, "message": f"Mesa {mesa.numero} separada de la agrupación."}

    async def _log(self, user_id: int, accion: str, detalles: Any, ip: str | None) -> None:
        try:
            self._repo.log_actividad(user_id, accion, detalles, ip)
            await self._repo.commit()
        except Exception:
            pass
