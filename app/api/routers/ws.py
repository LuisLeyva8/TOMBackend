import asyncio

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.api.routers import register
from app.core.events import manager
from app.core.security import decode_jwt, token_blacklist_hash
from app.domain.roles import Rol
from app.infrastructure.database import SessionLocal
from app.models import JwtBlacklist

router = register(APIRouter(tags=["ws"]))


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket, token: str = Query(...)) -> None:
    payload = decode_jwt(token)
    if payload is None:
        await ws.close(code=4001, reason="Token inválido")
        return

    async with SessionLocal() as session:
        blacklisted = await session.scalar(
            select(JwtBlacklist.id).where(JwtBlacklist.token == token_blacklist_hash(token))
        )
    if blacklisted is not None:
        await ws.close(code=4001, reason="Token inválido")
        return

    user_id: int = payload["user_id"]
    role = Rol(payload["categoria_id"])

    if role == Rol.COCINERO:
        channels = ["cocina", "mesas"]
    elif role == Rol.MESERO:
        channels = ["mesas", f"requests:{user_id}"]
    elif role == Rol.CAJERO:
        channels = ["mesas"]
    else:
        channels = ["mesas", "cocina"]

    await manager.connect(ws, channels)
    try:
        while True:
            try:
                text = await asyncio.wait_for(ws.receive_text(), timeout=25.0)
                if text == "ping":
                    await ws.send_text('{"type":"pong"}')
            except asyncio.TimeoutError:
                try:
                    await ws.send_text('{"type":"ping"}')
                except Exception:
                    break
    except (WebSocketDisconnect, Exception):
        pass
    finally:
        manager.disconnect(ws)
