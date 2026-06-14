from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.core.serialization import fmt_datetime
from app.domain.exceptions import DomainError
from app.repositories.empleados_repository import EmpleadosRepository
from app.schemas.empleados import EmpleadoCreateRequest, EmpleadoUpdateRequest

_USUARIO_TAKEN = "The usuario has already been taken."
_CATEGORIA_INVALID = "The selected categoria id is invalid."


def _validation_error(campo: str, mensaje: str) -> DomainError:
    return DomainError(
        mensaje,
        status_code=422,
        body={"message": mensaje, "errors": {campo: [mensaje]}},
    )


def _foto_url(foto: str | None, base_url: str) -> str | None:
    if foto and foto.startswith("/storage/"):
        return f"{base_url.rstrip('/')}{foto}"
    return foto


class EmpleadosService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = EmpleadosRepository(session)

    async def listar(self, base_url: str) -> dict[str, Any]:
        rows = await self._repo.list_activos()
        stats = await self._repo.login_stats()
        con_huella = await self._repo.usuarios_con_huella()
        trabajando_ids = await self._repo.sesiones_activas_ids()

        empleados = []
        for row in rows:
            total_logins, intentos_fallidos = stats.get(row.id, (0, 0))
            empleados.append(
                {
                    "id": row.id,
                    "usuario": row.usuario,
                    "nombre": row.nombre,
                    "email": row.email,
                    "telefono": row.telefono,
                    "categoria_id": row.categoria_id,
                    "categoria_nombre": row.categoria_nombre,
                    "estado": row.estado,
                    "foto": _foto_url(row.foto, base_url),
                    "ultimo_login": fmt_datetime(row.ultimo_login),
                    "total_logins": total_logins,
                    "intentos_fallidos": intentos_fallidos,
                    "has_biometric": row.id in con_huella,
                    "trabajando": row.id in trabajando_ids,
                }
            )

        categorias = await self._repo.categorias_por_id()
        logs = [
            {
                "id": row.id,
                "fecha": fmt_datetime(row.fecha),
                "ip": row.ip,
                "estado": row.estado,
                "usuario": row.usuario,
                "nombre": row.nombre,
                "categoria_id": row.categoria_id,
                "categoria_nombre": categorias.get(row.categoria_id, "Sin categoría"),
            }
            for row in await self._repo.logs_recientes()
        ]

        return {"error": False, "empleados": empleados, "logs": logs}

    async def crear(
        self, body: EmpleadoCreateRequest, actor_id: int, ip: str | None
    ) -> dict[str, Any]:
        if await self._repo.usuario_existe(body.usuario):
            raise _validation_error("usuario", _USUARIO_TAKEN)
        if not await self._repo.categoria_existe(body.categoria_id):
            raise _validation_error("categoria_id", _CATEGORIA_INVALID)

        empleado_id = await self._repo.create(
            {
                "usuario": body.usuario,
                "nombre": body.nombre,
                "email": body.email,
                "telefono": body.telefono,
                "categoria_id": body.categoria_id,
                "password": hash_password(body.password),
                "estado": "activo",
                "foto": body.foto,
            }
        )
        await self._repo.log_actividad(
            actor_id, "creacion_empleado", ip, f"ID: {empleado_id}, Usuario: {body.usuario}"
        )
        await self._repo.commit()
        return {"error": False, "message": "Empleado creado exitosamente.", "id": empleado_id}

    async def actualizar(
        self, empleado_id: int, body: EmpleadoUpdateRequest, actor_id: int, ip: str | None
    ) -> dict[str, Any]:
        if await self._repo.usuario_existe(body.usuario, excepto_id=empleado_id):
            raise _validation_error("usuario", _USUARIO_TAKEN)
        if not await self._repo.categoria_existe(body.categoria_id):
            raise _validation_error("categoria_id", _CATEGORIA_INVALID)

        valores: dict[str, Any] = {
            "usuario": body.usuario,
            "nombre": body.nombre,
            "email": body.email,
            "telefono": body.telefono,
            "categoria_id": body.categoria_id,
            "estado": body.estado if body.estado is not None else "activo",
        }
        if body.foto_enviada():
            valores["foto"] = body.foto
        if body.password:
            valores["password"] = hash_password(body.password)

        await self._repo.update(empleado_id, valores)
        await self._repo.log_actividad(
            actor_id, "actualizacion_empleado", ip, f"ID: {empleado_id}, Usuario: {body.usuario}"
        )
        await self._repo.commit()
        return {"error": False, "message": "Empleado actualizado correctamente."}

    async def eliminar(self, empleado_id: int, actor_id: int, ip: str | None) -> dict[str, Any]:
        await self._repo.update(empleado_id, {"estado": "inactivo"})
        await self._repo.log_actividad(actor_id, "eliminacion_empleado", ip, f"ID: {empleado_id}")
        await self._repo.commit()
        return {"error": False, "message": "Empleado eliminado correctamente."}
