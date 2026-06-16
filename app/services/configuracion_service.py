from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.core.serialization import fmt_datetime
from app.domain.exceptions import ConflictError, NotFoundError
from app.models import Negocio, Usuario
from app.repositories.configuracion_repository import ConfiguracionRepository
from app.schemas.configuracion import NegocioUpdateRequest, PerfilUpdateRequest


def _limpiar_storage_path(valor: str) -> str:
    if "/storage/" in valor:
        return "/storage/" + valor.split("/storage/", 1)[1]
    return valor


def _storage_url(valor: str | None, base_url: str) -> str | None:
    if valor and valor.startswith("/storage/"):
        return f"{base_url.rstrip('/')}{valor}"
    return valor


def _negocio_dict(negocio: Negocio) -> dict[str, Any]:
    return {
        "id": negocio.id,
        "nombre": negocio.nombre,
        "razon_social": negocio.razon_social,
        "rfc": negocio.rfc,
        "slug": negocio.slug,
        "logo": negocio.logo,
        "direccion": negocio.direccion,
        "telefono": negocio.telefono,
        "email": negocio.email,
        "horario": negocio.horario,
        "redes_sociales": negocio.redes_sociales,
        "tipo_asignacion_mesas": negocio.tipo_asignacion_mesas,
        "created_at": fmt_datetime(negocio.created_at),
        "updated_at": fmt_datetime(negocio.updated_at),
    }


def _perfil_dict(usuario: Usuario) -> dict[str, Any]:
    return {
        "id": usuario.id,
        "usuario": usuario.usuario,
        "nombre": usuario.nombre,
        "apellido": usuario.apellido,
        "email": usuario.email,
        "telefono": usuario.telefono,
        "foto_perfil": usuario.foto_perfil,
        "foto": usuario.foto,
        "categoria_id": usuario.categoria_id,
        "pregunta_seguridad": usuario.pregunta_seguridad,
        "respuesta_seguridad": usuario.respuesta_seguridad,
        "estado": usuario.estado,
        "tema": usuario.tema,
        "qr_token": usuario.qr_token,
        "limpiar_historial_at": fmt_datetime(usuario.limpiar_historial_at),
        "fecha_registro": fmt_datetime(usuario.fecha_registro),
        "ultimo_login": fmt_datetime(usuario.ultimo_login),
        "created_at": fmt_datetime(usuario.created_at),
        "updated_at": fmt_datetime(usuario.updated_at),
    }


class ConfiguracionService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = ConfiguracionRepository(session)

    async def get_negocio(self) -> dict[str, Any]:
        negocio = await self._repo.first_negocio()
        if negocio is None:
            negocio = Negocio(
                nombre="Mi Negocio",
                direccion="",
                telefono="",
                email="",
                horario="",
                tipo_asignacion_mesas="estatica",
                redes_sociales=None,
            )
            self._repo.add_negocio(negocio)
            await self._repo.commit()
        return {"error": False, "data": _negocio_dict(negocio)}

    async def update_negocio(self, body: NegocioUpdateRequest) -> dict[str, Any]:
        negocio = await self._repo.first_negocio()
        if negocio is None:
            negocio = Negocio()
            self._repo.add_negocio(negocio)

        old_tipo = negocio.tipo_asignacion_mesas
        data = body.datos_enviados()

        if data.get("logo"):
            data["logo"] = _limpiar_storage_path(data["logo"])

        for campo, valor in data.items():
            setattr(negocio, campo, valor)
        # Paridad Laravel: el negocio se guarda ANTES del guard de órdenes activas,
        # por lo que el cambio de modo persiste aunque se responda 409.
        await self._repo.commit()

        if "tipo_asignacion_mesas" in data and data["tipo_asignacion_mesas"] != old_tipo:
            ordenes_activas = await self._repo.count_ordenes_activas()
            if ordenes_activas > 0 and not body.force_bool():
                raise ConflictError(
                    "Cambio de modo requiere confirmación",
                    body={
                        "error": True,
                        "requiere_confirmacion": True,
                        "ordenes_activas": ordenes_activas,
                        "message": (
                            f"Hay {ordenes_activas} orden(es) activa(s). Cambiar de modo "
                            "cancelará todas. Envía force=true para confirmar."
                        ),
                    },
                )
            await self._repo.reset_mesas()
            if ordenes_activas > 0:
                await self._repo.cancelar_ordenes_activas()
            await self._repo.commit()

        sufijo = " y estados reiniciados" if data.get("tipo_asignacion_mesas") != old_tipo else ""
        return {
            "error": False,
            "message": f"Configuración de negocio actualizada{sufijo}",
            "data": _negocio_dict(negocio),
        }

    def get_perfil(self, usuario: Usuario, base_url: str) -> dict[str, Any]:
        data = _perfil_dict(usuario)
        data["foto"] = _storage_url(data["foto"], base_url)
        data["foto_perfil"] = _storage_url(data["foto_perfil"], base_url)
        return {"error": False, "data": data}

    async def update_perfil(self, usuario_id: int, body: PerfilUpdateRequest) -> dict[str, Any]:
        usuario = await self._repo.get_usuario(usuario_id)
        if usuario is None:
            raise NotFoundError(
                "Usuario no encontrado",
                body={"error": True, "message": "Usuario no encontrado"},
            )

        data = body.datos_enviados()
        if data.get("foto_perfil"):
            data["foto_perfil"] = _limpiar_storage_path(data["foto_perfil"])

        if data.get("password"):
            data["password"] = hash_password(data["password"])
        elif "password" in data:
            del data["password"]

        if data.get("foto_perfil") is not None:
            data["foto"] = data["foto_perfil"]

        for campo, valor in data.items():
            setattr(usuario, campo, valor)
        await self._repo.commit()

        return {
            "error": False,
            "message": "Perfil actualizado correctamente",
            "data": _perfil_dict(usuario),
        }
