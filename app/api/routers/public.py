from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routers import register
from app.infrastructure.database import get_db
from app.models import Mesa, Negocio, Producto

router = register(APIRouter(tags=["public"]))

SessionDep = Annotated[AsyncSession, Depends(get_db)]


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
