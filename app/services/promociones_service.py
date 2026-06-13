import os
import uuid
from datetime import time
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.timeutils import now_mx
from app.models import GrupoModificador, Promocion


def _storage_url(base_url: str, path: str | None) -> str | None:
    if not path:
        return None
    if path.startswith(("http://", "https://", "data:")):
        return path
    return f"{base_url.rstrip('/')}/storage/{path.lstrip('/')}"


def _save_upload(data: bytes, subdir: str, ext: str) -> str:
    settings = get_settings()
    dest_dir = Path(settings.storage_path) / subdir
    dest_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{ext}"
    (dest_dir / filename).write_bytes(data)
    return f"{subdir}/{filename}"


def _delete_file(path: str | None) -> None:
    if not path:
        return
    settings = get_settings()
    full = Path(settings.storage_path) / path
    try:
        full.unlink(missing_ok=True)
    except OSError:
        pass


class PromocionesService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _serialize(self, p: Promocion, base_url: str) -> dict[str, Any]:
        return {
            "id": p.id,
            "titulo": p.titulo,
            "descripcion": p.descripcion,
            "precio_especial": str(p.precio_especial) if p.precio_especial else None,
            "imagen": p.imagen,
            "imagen_ai": p.imagen_ai,
            "imagen_url": _storage_url(base_url, p.imagen),
            "imagen_ai_url": _storage_url(base_url, p.imagen_ai),
            "estado": p.estado,
            "visible_mesero": p.visible_mesero,
            "dias_semana": p.dias_semana,
            "todo_el_dia": p.todo_el_dia,
            "hora_inicio": str(p.hora_inicio) if p.hora_inicio else None,
            "hora_fin": str(p.hora_fin) if p.hora_fin else None,
            "created_at": p.created_at.isoformat() if p.created_at else None,
        }

    async def index(self, base_url: str) -> dict[str, Any]:
        stmt = select(Promocion).order_by(Promocion.created_at.desc())
        rows = await self._session.scalars(stmt)
        return {
            "error": False,
            "promociones": [self._serialize(p, base_url) for p in rows.all()],
        }

    async def crear(
        self,
        base_url: str,
        titulo: str,
        descripcion: str | None,
        precio_especial: Decimal | None,
        imagen_bytes: bytes | None,
        imagen_ext: str | None,
        imagen_ai_bytes: bytes | None,
        imagen_ai_ext: str | None,
        dias_semana: list[int] | None,
        todo_el_dia: bool,
        hora_inicio: str | None,
        hora_fin: str | None,
    ) -> dict[str, Any]:
        now = now_mx()
        imagen_path = _save_upload(imagen_bytes, "promociones", imagen_ext) if imagen_bytes else None
        imagen_ai_path = _save_upload(imagen_ai_bytes, "promociones/ai", imagen_ai_ext) if imagen_ai_bytes else None

        p = Promocion(
            titulo=titulo,
            descripcion=descripcion or "",
            precio_especial=precio_especial,
            imagen=imagen_path,
            imagen_ai=imagen_ai_path,
            estado="borrador",
            visible_mesero=0,
            dias_semana=dias_semana,
            todo_el_dia=todo_el_dia,
            hora_inicio=time.fromisoformat(hora_inicio) if hora_inicio and not todo_el_dia else None,
            hora_fin=time.fromisoformat(hora_fin) if hora_fin and not todo_el_dia else None,
            created_at=now,
            updated_at=now,
        )
        self._session.add(p)
        await self._session.flush()
        await self._session.commit()
        return {"error": False, "message": "Promoción creada.", "id": p.id}

    async def actualizar(
        self,
        promo_id: int,
        base_url: str,
        titulo: str,
        descripcion: str | None,
        precio_especial: Decimal | None,
        imagen_bytes: bytes | None,
        imagen_ext: str | None,
        imagen_ai_bytes: bytes | None,
        imagen_ai_ext: str | None,
        dias_semana: list[int] | None,
        todo_el_dia: bool,
        hora_inicio: str | None,
        hora_fin: str | None,
    ) -> dict[str, Any]:
        p = await self._session.get(Promocion, promo_id)
        valores: dict[str, Any] = {
            "titulo": titulo,
            "descripcion": descripcion or "",
            "precio_especial": precio_especial,
            "dias_semana": dias_semana,
            "todo_el_dia": todo_el_dia,
            "hora_inicio": time.fromisoformat(hora_inicio) if hora_inicio and not todo_el_dia else None,
            "hora_fin": time.fromisoformat(hora_fin) if hora_fin and not todo_el_dia else None,
            "updated_at": now_mx(),
        }
        if imagen_bytes and imagen_ext:
            if p:
                _delete_file(p.imagen)
            valores["imagen"] = _save_upload(imagen_bytes, "promociones", imagen_ext)
        if imagen_ai_bytes and imagen_ai_ext:
            if p:
                _delete_file(p.imagen_ai)
            valores["imagen_ai"] = _save_upload(imagen_ai_bytes, "promociones/ai", imagen_ai_ext)

        await self._session.execute(
            update(Promocion).where(Promocion.id == promo_id).values(**valores)
        )
        await self._session.commit()
        return {"error": False, "message": "Promoción actualizada."}

    async def aprobar(self, promo_id: int) -> dict[str, Any]:
        await self._session.execute(
            update(Promocion)
            .where(Promocion.id == promo_id)
            .values(estado="aprobada", updated_at=now_mx())
        )
        await self._session.commit()
        return {"error": False, "message": "Promoción aprobada."}

    async def toggle_visible(self, promo_id: int, visible: int) -> dict[str, Any]:
        await self._session.execute(
            update(Promocion)
            .where(Promocion.id == promo_id)
            .values(visible_mesero=visible, updated_at=now_mx())
        )
        await self._session.commit()
        return {"error": False, "message": "Visibilidad actualizada."}

    async def eliminar(self, promo_id: int) -> dict[str, Any]:
        p = await self._session.get(Promocion, promo_id)
        if p:
            _delete_file(p.imagen)
            _delete_file(p.imagen_ai)
            await self._session.delete(p)
            await self._session.commit()
        return {"error": False, "message": "Promoción eliminada."}

    async def mesero_index(self, base_url: str) -> dict[str, Any]:
        now = now_mx()
        dia_semana = now.weekday()
        # Python weekday: 0=Mon…6=Sun; PHP: 0=Sun,1=Mon…6=Sat
        php_dia = (dia_semana + 1) % 7
        hora_actual = now.strftime("%H:%M:%S")

        stmt = select(Promocion).where(Promocion.visible_mesero == 1).order_by(Promocion.created_at.desc())
        rows = await self._session.scalars(stmt)

        result = []
        for p in rows.all():
            if p.dias_semana:
                if isinstance(p.dias_semana, list) and php_dia not in p.dias_semana:
                    continue
            if not p.todo_el_dia and p.hora_inicio and p.hora_fin:
                h_ini = str(p.hora_inicio)
                h_fin = str(p.hora_fin)
                if hora_actual < h_ini or hora_actual > h_fin:
                    continue
            result.append(self._serialize(p, base_url))

        grupos_por_promo = await self._grupos_modificadores([p["id"] for p in result])
        for p in result:
            p["grupos_modificadores"] = grupos_por_promo.get(p["id"], [])

        return {"error": False, "promociones": result}

    async def _grupos_modificadores(self, promo_ids: list[int]) -> dict[int, list[dict[str, Any]]]:
        """Grupos de modificadores activos (con sus opciones activas) por promoción."""
        if not promo_ids:
            return {}
        grupos = (
            await self._session.execute(
                select(GrupoModificador)
                .options(selectinload(GrupoModificador.modificadores))
                .where(GrupoModificador.promocion_id.in_(promo_ids), GrupoModificador.activo == 1)
                .order_by(GrupoModificador.id)
            )
        ).scalars().all()
        resultado: dict[int, list[dict[str, Any]]] = {}
        for g in grupos:
            mods = [m for m in sorted(g.modificadores, key=lambda m: (m.orden, m.id)) if m.activo]
            if not mods:
                continue
            resultado.setdefault(g.promocion_id, []).append(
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
                        for m in mods
                    ],
                }
            )
        return resultado
