from decimal import Decimal
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.timeutils import now_mx
from app.models import ChefSuggestion, Producto


class SuggestionsService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def index(self) -> dict[str, Any]:
        stmt = (
            select(ChefSuggestion)
            .where(ChefSuggestion.status == "pending")
            .order_by(ChefSuggestion.created_at.desc())
        )
        rows = await self._session.scalars(stmt)
        suggestions = [
            {
                "id": s.id,
                "nombre": s.nombre,
                "descripcion": s.descripcion,
                "precio": str(s.precio),
                "categoria": s.categoria,
                "imagen": s.imagen,
                "status": s.status,
                "chef_id": s.chef_id,
                "created_at": s.created_at.isoformat() if s.created_at else None,
            }
            for s in rows.all()
        ]
        return {"error": False, "suggestions": suggestions}

    async def store(
        self,
        nombre: str,
        precio: Decimal,
        categoria: str,
        descripcion: str | None,
        imagen: str | None,
        chef_id: int | None,
    ) -> dict[str, Any]:
        now = now_mx()
        s = ChefSuggestion(
            nombre=nombre,
            descripcion=descripcion or "",
            precio=precio,
            categoria=categoria,
            imagen=imagen,
            status="pending",
            chef_id=chef_id,
            created_at=now,
            updated_at=now,
        )
        self._session.add(s)
        await self._session.flush()
        await self._session.commit()
        return {"error": False, "message": "Sugerencia enviada.", "id": s.id}

    async def accept(self, suggestion_id: int) -> dict[str, Any]:
        s = await self._session.get(ChefSuggestion, suggestion_id)
        if not s:
            return {"error": True, "message": "Sugerencia no encontrada."}

        now = now_mx()
        producto = Producto(
            nombre=s.nombre,
            descripcion=s.descripcion,
            precio=s.precio,
            categoria=s.categoria,
            imagen=s.imagen,
            habilitado=1,
            show_in_menu=True,
        )
        self._session.add(producto)
        await self._session.flush()

        await self._session.execute(
            update(ChefSuggestion)
            .where(ChefSuggestion.id == suggestion_id)
            .values(status="accepted", updated_at=now)
        )
        await self._session.commit()
        return {
            "error": False,
            "message": "Sugerencia aceptada y producto creado.",
            "producto_id": producto.id,
        }

    async def reject(self, suggestion_id: int) -> dict[str, Any]:
        await self._session.execute(
            update(ChefSuggestion)
            .where(ChefSuggestion.id == suggestion_id)
            .values(status="rejected", updated_at=now_mx())
        )
        await self._session.commit()
        return {"error": False, "message": "Sugerencia rechazada."}
