"""Consultas compartidas entre repositorios."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import OrdenItemModificador


async def modificadores_de_items(
    session: AsyncSession, item_ids: list[int]
) -> dict[int, list[dict[str, Any]]]:
    """Snapshot de modificadores por item de orden, indexado por orden_item_id."""
    if not item_ids:
        return {}
    rows = (
        await session.execute(
            select(
                OrdenItemModificador.orden_item_id,
                OrdenItemModificador.modificador_id,
                OrdenItemModificador.nombre,
                OrdenItemModificador.precio_extra,
            ).where(OrdenItemModificador.orden_item_id.in_(item_ids))
        )
    ).all()
    resultado: dict[int, list[dict[str, Any]]] = {}
    for r in rows:
        resultado.setdefault(r.orden_item_id, []).append(
            {
                "modificador_id": r.modificador_id,
                "nombre": r.nombre,
                "precio_extra": float(r.precio_extra or 0),
            }
        )
    return resultado
