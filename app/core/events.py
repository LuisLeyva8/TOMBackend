import asyncio
import json

from fastapi import WebSocket


class ConnectionManager:
    def __init__(self) -> None:
        self._channels: dict[str, set[WebSocket]] = {}

    async def connect(self, ws: WebSocket, channels: list[str]) -> None:
        await ws.accept()
        for ch in channels:
            self._channels.setdefault(ch, set()).add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        for ch in list(self._channels.keys()):
            self._channels[ch].discard(ws)
            if not self._channels[ch]:
                del self._channels[ch]

    async def broadcast(self, channel: str, event: dict) -> None:
        data = json.dumps(event, default=str)
        dead: set[WebSocket] = set()
        for ws in list(self._channels.get(channel, [])):
            try:
                await ws.send_text(data)
            except Exception:
                dead.add(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()
