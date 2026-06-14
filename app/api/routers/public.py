from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routers import register
from app.infrastructure.database import get_db
from app.models import Mesa, Negocio, Producto, Promocion

router = register(APIRouter(tags=["public"]))

SessionDep = Annotated[AsyncSession, Depends(get_db)]

_DIAS_NOMBRES = {0: "Dom", 1: "Lun", 2: "Mar", 3: "Mié", 4: "Jue", 5: "Vie", 6: "Sáb"}


def _storage_url(base: str, path: str | None) -> str | None:
    if not path:
        return None
    if path.startswith(("http://", "https://", "data:")):
        return path
    return f"{base}/storage/{path.lstrip('/')}"


@router.get("/menu/{slug}")
async def get_menu(
    slug: str,
    request: Request,
    session: SessionDep,
) -> dict[str, Any]:
    negocio = await session.scalar(select(Negocio).where(Negocio.slug == slug))
    if not negocio:
        negocio = await session.scalar(select(Negocio).limit(1))
    if not negocio:
        return {"error": True, "message": "Configuración de negocio no encontrada."}

    base = str(request.base_url).rstrip("/")

    stmt = (
        select(Producto)
        .where(Producto.habilitado == 1, Producto.show_in_menu.is_(True))
        .order_by(Producto.categoria, Producto.nombre)
    )
    rows = await session.scalars(stmt)

    def _img(path: str | None) -> str | None:
        if not path:
            return None
        if path.startswith(("data:", "http://", "https://")):
            return path
        return f"{base}/{path.lstrip('/')}"

    categorias: dict[str, list[dict[str, Any]]] = {}
    for p in rows.all():
        cat = p.categoria or "General"
        categorias.setdefault(cat, []).append(
            {
                "name": p.nombre,
                "description": p.descripcion or "",
                "price": float(p.precio),
                "image": _img(p.imagen),
            }
        )

    # Promotions: approved + visible
    promo_rows = await session.scalars(
        select(Promocion)
        .where(Promocion.estado == "aprobada", Promocion.visible_mesero == 1)
        .order_by(Promocion.created_at.desc())
    )
    promotions_list: list[dict[str, Any]] = []
    for p in promo_rows.all():
        dias = (
            [_DIAS_NOMBRES.get(d, str(d)) for d in p.dias_semana]
            if p.dias_semana
            else None
        )
        hora_inicio = str(p.hora_inicio)[:5] if p.hora_inicio else None
        hora_fin = str(p.hora_fin)[:5] if p.hora_fin else None
        promotions_list.append(
            {
                "id": p.id,
                "titulo": p.titulo,
                "descripcion": p.descripcion or "",
                "precio_especial": float(p.precio_especial) if p.precio_especial else None,
                "imagen_url": _storage_url(base, p.imagen_ai or p.imagen),
                "dias_semana": dias,
                "todo_el_dia": bool(p.todo_el_dia),
                "hora_inicio": hora_inicio,
                "hora_fin": hora_fin,
            }
        )

    return {
        "error": False,
        "restaurant": {
            "name": negocio.nombre,
            "logo": _img(negocio.logo),
            "address": negocio.direccion,
            "phone": negocio.telefono,
            "schedule": negocio.horario,
            "social_media": negocio.redes_sociales,
        },
        "categories": [{"name": cat, "products": items} for cat, items in categorias.items()],
        "promotions": promotions_list,
    }


@router.get("/public/tables")
async def public_tables(session: SessionDep) -> dict[str, Any]:
    stmt = (
        select(Mesa.id, Mesa.numero)
        .where(Mesa.estado != "mantenimiento")
        .order_by(Mesa.numero)
    )
    result = await session.execute(stmt)
    return {"error": False, "mesas": [{"id": r.id, "numero": r.numero} for r in result.all()]}
