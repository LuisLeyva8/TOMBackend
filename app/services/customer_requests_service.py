import asyncio
import base64
import secrets
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.events import manager
from app.core.timeutils import now_mx
from app.models import CustomerRequest, Mesa, Usuario


class CustomerRequestsService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ── Public ────────────────────────────────────────────────────────────────

    async def get_public_table_info(self, token: str) -> dict[str, Any] | None:
        mesa = await self._session.scalar(
            select(Mesa).where(Mesa.qr_token == token)
        )
        if mesa:
            waiter_name = "No asignado"
            if mesa.mesero_id:
                w = await self._session.get(Usuario, mesa.mesero_id)
                if w:
                    waiter_name = w.nombre
            return {
                "type": "table",
                "table_id": mesa.id,
                "table_number": mesa.numero,
                "waiter_name": waiter_name,
            }

        waiter = await self._session.scalar(
            select(Usuario).where(Usuario.qr_token == token)
        )
        if waiter:
            return {"type": "waiter", "waiter_name": waiter.nombre}

        return None

    async def public_store(
        self,
        token: str,
        request_type: str,
        message: str | None,
        table_id: int | None,
    ) -> dict[str, Any]:
        waiter = await self._session.scalar(
            select(Usuario).where(Usuario.qr_token == token)
        )
        mesa: Mesa | None = None

        if not waiter:
            mesa = await self._session.scalar(
                select(Mesa).where(Mesa.qr_token == token)
            )
            if not mesa:
                return {"error": True, "message": "Token inválido", "status_code": 404}
            if not mesa.mesero_id:
                return {
                    "error": True,
                    "message": "Esta mesa no tiene un mesero asignado actualmente.",
                    "status_code": 400,
                }
            waiter = await self._session.get(Usuario, mesa.mesero_id)
            if not waiter:
                return {
                    "error": True,
                    "message": "No se encontró el mesero asignado a esta mesa.",
                    "status_code": 404,
                }

        now = now_mx()
        cr = CustomerRequest(
            waiter_id=waiter.id,
            table_id=mesa.id if mesa else table_id,
            request_type=request_type,
            message=message,
            status="pending",
            created_at=now,
            updated_at=now,
        )
        self._session.add(cr)
        await self._session.flush()
        await self._session.commit()
        asyncio.create_task(manager.broadcast(f"requests:{waiter.id}", {
            "type": "request_new",
            "data": {
                "id": cr.id,
                "waiter_id": cr.waiter_id,
                "table_id": cr.table_id,
                "request_type": cr.request_type,
                "message": cr.message,
                "status": cr.status,
            },
        }))
        return {
            "message": "Solicitud enviada con éxito",
            "data": {
                "id": cr.id,
                "waiter_id": cr.waiter_id,
                "table_id": cr.table_id,
                "request_type": cr.request_type,
                "message": cr.message,
                "status": cr.status,
            },
        }

    # ── Mesero ────────────────────────────────────────────────────────────────

    async def index(self, waiter_id: int) -> list[dict[str, Any]]:
        stmt = (
            select(CustomerRequest)
            .where(
                CustomerRequest.waiter_id == waiter_id,
                CustomerRequest.status.in_(["pending", "in_process"]),
            )
            .order_by(CustomerRequest.created_at.desc())
        )
        rows = await self._session.scalars(stmt)
        return [
            {
                "id": r.id,
                "waiter_id": r.waiter_id,
                "table_id": r.table_id,
                "request_type": r.request_type,
                "message": r.message,
                "status": r.status,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "mesa": {"numero": r.mesa.numero} if r.mesa else None,
            }
            for r in rows.all()
        ]

    async def update_status(
        self, request_id: int, waiter_id: int, status: str
    ) -> dict[str, Any]:
        cr = await self._session.scalar(
            select(CustomerRequest).where(
                CustomerRequest.id == request_id,
                CustomerRequest.waiter_id == waiter_id,
            )
        )
        if not cr:
            return {"error": True, "message": "Solicitud no encontrada.", "status_code": 404}
        cr.status = status
        cr.updated_at = now_mx()
        await self._session.commit()
        return {"message": "Estado actualizado", "data": {"id": cr.id, "status": cr.status}}

    # ── QR tokens ─────────────────────────────────────────────────────────────

    async def generate_user_qr_token(self, user_id: int) -> dict[str, Any]:
        user = await self._session.get(Usuario, user_id)
        if not user:
            return {"error": True, "message": "Usuario no encontrado.", "status_code": 404}
        user.qr_token = secrets.token_urlsafe(24)
        await self._session.commit()
        return {
            "message": "Token QR generado con éxito",
            "qr_token": user.qr_token,
        }

    async def generate_table_qr_token(self, mesa_id: int) -> dict[str, Any]:
        mesa = await self._session.get(Mesa, mesa_id)
        if not mesa:
            return {"error": True, "message": "Mesa no encontrada.", "status_code": 404}
        mesa.qr_token = secrets.token_urlsafe(24)
        await self._session.commit()
        return {
            "message": "Token QR de mesa generado con éxito",
            "qr_token": mesa.qr_token,
        }

    async def clear_table_qr_token(self, mesa_id: int) -> dict[str, Any]:
        mesa = await self._session.get(Mesa, mesa_id)
        if not mesa:
            return {"error": True, "message": "Mesa no encontrada.", "status_code": 404}
        mesa.qr_token = None
        await self._session.commit()
        return {"message": "Token QR de mesa invalidado con éxito"}

    async def get_table_qr_image(self, mesa_id: int, base_url: str) -> dict[str, Any]:
        mesa = await self._session.get(Mesa, mesa_id)
        if not mesa:
            return {"error": True, "message": "Mesa no encontrada.", "status_code": 404}
        if not mesa.qr_token:
            return {"error": True, "message": "Esta mesa no tiene un token QR", "status_code": 404}

        settings = get_settings()
        frontend_url = settings.cors_allowed_origins.split(",")[0].strip()
        qr_data = f"{frontend_url}/w/{mesa.qr_token}"

        try:
            import httpx

            qr_url = f"https://api.qrserver.com/v1/create-qr-code/?size=400x400&data={qr_data}"
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(qr_url)
                resp.raise_for_status()
            b64 = base64.b64encode(resp.content).decode()
            return {
                "error": False,
                "image": f"data:image/png;base64,{b64}",
                "mesa": mesa.numero,
                "token": mesa.qr_token,
            }
        except Exception as exc:
            return {"error": True, "message": f"Error al generar el QR: {exc}", "status_code": 500}
