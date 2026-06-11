from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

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
        return {"error": False, "message": "Estado de mesa actualizado."}

    async def eliminar(self, mesa_id: int) -> dict[str, Any]:
        await self._repo.eliminar_mesa(mesa_id)
        await self._repo.commit()
        return {"error": False, "message": "Mesa eliminada correctamente."}

    async def asignar_mesero(self, mesa_id: int, mesero_id: int | None) -> dict[str, Any]:
        if mesero_id is not None and not await self._repo.usuario_existe(mesero_id):
            raise _error_validacion("mesero_id", "The selected mesero id is invalid.")

        await self._repo.actualizar_mesa(mesa_id, {"mesero_id": mesero_id})
        await self._repo.commit()
        return {"error": False, "message": "Mesa asignada correctamente."}

    async def reasignar_mesero(self, mesa_id: int, mesero_id: int) -> dict[str, Any]:
        if not await self._repo.usuario_existe(mesero_id):
            raise _error_validacion("mesero_id", "The selected mesero id is invalid.")

        await self._repo.actualizar_mesa(mesa_id, {"mesero_id": mesero_id})
        mesa = await self._repo.get_mesa(mesa_id)
        if mesa:
            await self._repo.transferir_ordenes_activas(str(mesa.numero), mesero_id)
        await self._repo.commit()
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

        await self._repo.commit()
        return {"error": False, "message": "Cambio de mesa realizado con éxito."}

    async def _log(self, user_id: int, accion: str, detalles: Any, ip: str | None) -> None:
        try:
            self._repo.log_actividad(user_id, accion, detalles, ip)
            await self._repo.commit()
        except Exception:
            pass
