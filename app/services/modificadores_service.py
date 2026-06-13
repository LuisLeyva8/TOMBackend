from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.exceptions import NotFoundError
from app.models import GrupoModificador, Modificador
from app.repositories.modificadores_repository import ModificadoresRepository
from app.schemas.modificadores import (
    GrupoModificadorCreateRequest,
    GrupoModificadorUpdateRequest,
    ModificadorCreateRequest,
    ModificadorUpdateRequest,
)


def _modificador_dict(m: Modificador) -> dict[str, Any]:
    return {
        "id": m.id,
        "grupo_id": m.grupo_id,
        "nombre": m.nombre,
        "precio_extra": float(m.precio_extra or 0),
        "por_defecto": bool(m.por_defecto),
        "activo": m.activo,
        "orden": m.orden,
    }


def _grupo_dict(g: GrupoModificador, solo_activos: bool = False) -> dict[str, Any]:
    mods = sorted(g.modificadores, key=lambda m: (m.orden, m.id))
    if solo_activos:
        mods = [m for m in mods if m.activo]
    return {
        "id": g.id,
        "producto_id": g.producto_id,
        "promocion_id": g.promocion_id,
        "nombre": g.nombre,
        "seleccion_multiple": bool(g.seleccion_multiple),
        "activo": g.activo,
        "modificadores": [_modificador_dict(m) for m in mods],
    }


class ModificadoresService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = ModificadoresRepository(session)

    async def _grupo_o_404(self, grupo_id: int) -> GrupoModificador:
        grupo = await self._repo.get_grupo(grupo_id)
        if grupo is None:
            raise NotFoundError("Grupo no encontrado", body={"error": True, "message": "Grupo de modificadores no encontrado"})
        return grupo

    async def _modificador_o_404(self, modificador_id: int) -> Modificador:
        mod = await self._repo.get_modificador(modificador_id)
        if mod is None:
            raise NotFoundError("Modificador no encontrado", body={"error": True, "message": "Modificador no encontrado"})
        return mod

    async def listar_por_producto(self, producto_id: int) -> dict[str, Any]:
        if await self._repo.get_producto(producto_id) is None:
            raise NotFoundError("Producto no encontrado", body={"error": True, "message": "Producto no encontrado"})
        grupos = await self._repo.grupos_de_producto(producto_id)
        return {"error": False, "grupos": [_grupo_dict(g) for g in grupos]}

    async def crear_grupo(
        self, producto_id: int, body: GrupoModificadorCreateRequest, user_id: int, ip: str | None
    ) -> dict[str, Any]:
        if await self._repo.get_producto(producto_id) is None:
            raise NotFoundError("Producto no encontrado", body={"error": True, "message": "Producto no encontrado"})
        grupo = await self._repo.crear_grupo(producto_id, body.nombre, body.seleccion_multiple)
        self._repo.log_actividad(
            user_id,
            f"Creó grupo de modificadores '{body.nombre}' para producto {producto_id}",
            {"producto_id": producto_id, "grupo_id": grupo.id},
            ip,
        )
        await self._repo.commit()
        return {"error": False, "message": "Grupo creado correctamente.", "id": grupo.id}

    async def listar_por_promocion(self, promocion_id: int) -> dict[str, Any]:
        if await self._repo.get_promocion(promocion_id) is None:
            raise NotFoundError("Promoción no encontrada", body={"error": True, "message": "Promoción no encontrada"})
        grupos = await self._repo.grupos_de_promocion(promocion_id)
        return {"error": False, "grupos": [_grupo_dict(g) for g in grupos]}

    async def crear_grupo_promocion(
        self, promocion_id: int, body: GrupoModificadorCreateRequest, user_id: int, ip: str | None
    ) -> dict[str, Any]:
        if await self._repo.get_promocion(promocion_id) is None:
            raise NotFoundError("Promoción no encontrada", body={"error": True, "message": "Promoción no encontrada"})
        grupo = await self._repo.crear_grupo(None, body.nombre, body.seleccion_multiple, promocion_id=promocion_id)
        self._repo.log_actividad(
            user_id,
            f"Creó grupo de modificadores '{body.nombre}' para promoción {promocion_id}",
            {"promocion_id": promocion_id, "grupo_id": grupo.id},
            ip,
        )
        await self._repo.commit()
        return {"error": False, "message": "Grupo creado correctamente.", "id": grupo.id}

    async def actualizar_grupo(
        self, grupo_id: int, body: GrupoModificadorUpdateRequest, user_id: int, ip: str | None
    ) -> dict[str, Any]:
        await self._grupo_o_404(grupo_id)
        valores = body.model_dump(exclude_unset=True, exclude_none=True)
        if valores:
            await self._repo.actualizar_grupo(grupo_id, valores)
            self._repo.log_actividad(
                user_id, f"Actualizó grupo de modificadores {grupo_id}", {"grupo_id": grupo_id, **{k: str(v) for k, v in valores.items()}}, ip
            )
            await self._repo.commit()
        return {"error": False, "message": "Grupo actualizado correctamente."}

    async def eliminar_grupo(self, grupo_id: int, user_id: int, ip: str | None) -> dict[str, Any]:
        await self._grupo_o_404(grupo_id)
        await self._repo.eliminar_grupo(grupo_id)
        self._repo.log_actividad(user_id, f"Eliminó grupo de modificadores {grupo_id}", {"grupo_id": grupo_id}, ip)
        await self._repo.commit()
        return {"error": False, "message": "Grupo eliminado correctamente."}

    async def crear_modificador(
        self, grupo_id: int, body: ModificadorCreateRequest, user_id: int, ip: str | None
    ) -> dict[str, Any]:
        grupo = await self._grupo_o_404(grupo_id)
        mod = await self._repo.crear_modificador(grupo_id, body.model_dump())
        if body.por_defecto and not grupo.seleccion_multiple:
            await self._repo.limpiar_otros_defaults(grupo_id, mod.id)
        self._repo.log_actividad(
            user_id,
            f"Creó modificador '{body.nombre}' en grupo {grupo_id}",
            {"grupo_id": grupo_id, "modificador_id": mod.id},
            ip,
        )
        await self._repo.commit()
        return {"error": False, "message": "Modificador creado correctamente.", "id": mod.id}

    async def actualizar_modificador(
        self, modificador_id: int, body: ModificadorUpdateRequest, user_id: int, ip: str | None
    ) -> dict[str, Any]:
        mod = await self._modificador_o_404(modificador_id)
        valores = body.model_dump(exclude_unset=True, exclude_none=True)
        if valores:
            await self._repo.actualizar_modificador(modificador_id, valores)
            if valores.get("por_defecto"):
                grupo = await self._repo.get_grupo(mod.grupo_id)
                if grupo and not grupo.seleccion_multiple:
                    await self._repo.limpiar_otros_defaults(mod.grupo_id, modificador_id)
            self._repo.log_actividad(
                user_id,
                f"Actualizó modificador {modificador_id}",
                {"modificador_id": modificador_id, **{k: str(v) for k, v in valores.items()}},
                ip,
            )
            await self._repo.commit()
        return {"error": False, "message": "Modificador actualizado correctamente."}

    async def eliminar_modificador(self, modificador_id: int, user_id: int, ip: str | None) -> dict[str, Any]:
        await self._modificador_o_404(modificador_id)
        await self._repo.eliminar_modificador(modificador_id)
        self._repo.log_actividad(user_id, f"Eliminó modificador {modificador_id}", {"modificador_id": modificador_id}, ip)
        await self._repo.commit()
        return {"error": False, "message": "Modificador eliminado correctamente."}
