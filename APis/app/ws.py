"""WebSocket hub: streams public market data and owner-scoped alerts."""

import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from . import db
from .alerts import alert_engine
from .binance_stream import stream
from .p2p import aggregator

log = logging.getLogger("rp.ws")

router = APIRouter()
AUTH_PROTOCOL_PREFIX = "rp-auth."


def _websocket_identity(ws: WebSocket) -> tuple[str | None, str | None]:
    """Resolve an optional bearer token carried as a WebSocket subprotocol.

    Browser WebSockets cannot set Authorization headers. A subprotocol avoids
    putting long-lived session tokens in request URLs and access logs.
    """
    requested = [
        item.strip()
        for item in ws.headers.get("sec-websocket-protocol", "").split(",")
        if item.strip()
    ]
    protocol = next((p for p in requested if p.startswith(AUTH_PROTOCOL_PREFIX)), None)
    if not protocol:
        return None, None
    token = protocol[len(AUTH_PROTOCOL_PREFIX) :]
    session = db.get_session(token) if token else None
    user = db.get_user(session["user_id"]) if session else None
    if not user:
        return None, None
    return user["id"], protocol


class WSHub:
    def __init__(self):
        self.clients: dict[WebSocket, str | None] = {}
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket, user_id: str | None = None, subprotocol: str | None = None):
        await ws.accept(subprotocol=subprotocol)
        async with self._lock:
            self.clients[ws] = user_id

    async def disconnect(self, ws: WebSocket):
        async with self._lock:
            self.clients.pop(ws, None)

    async def broadcast(self, message: dict):
        if not self.clients:
            return
        data = json.dumps(message, default=str)
        event = message.get("data") or {}
        owner = event.get("user_id") if message.get("type") == "alert" else None
        async with self._lock:
            targets = [
                ws for ws, user_id in self.clients.items()
                if owner is None or user_id == owner
            ]
        if not targets:
            return
        # Concurrent sends: one stalled client must not block the others (this
        # runs inside the Binance read loop, so blocking stalls all prices).
        results = await asyncio.gather(
            *(ws.send_text(data) for ws in targets), return_exceptions=True
        )
        dead = [ws for ws, res in zip(targets, results, strict=True) if isinstance(res, Exception)]
        for ws in dead:
            await self.disconnect(ws)


hub = WSHub()


def _snapshot() -> dict:
    from .p2p import compute_premium, get_interbank_rate, get_p2p_state, premium_history

    p2p_state = get_p2p_state()
    interbank = get_interbank_rate()
    return {
        "type": "snapshot",
        "data": {
            "tickers": stream.tickers,
            "stream_connected": stream.connected,
            "p2p": {
                "p2p": p2p_state,
                "interbank": interbank,
                "premium": compute_premium(p2p_state, interbank),
                "ma": premium_history.moving_average(),
            },
        },
    }


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    user_id, subprotocol = _websocket_identity(ws)
    await hub.connect(ws, user_id=user_id, subprotocol=subprotocol)
    try:
        await ws.send_text(json.dumps(_snapshot(), default=str))
        while True:
            # Clients may send pings; we just drain the receive queue.
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        log.debug("ws closed: %s", exc)
    finally:
        await hub.disconnect(ws)


async def start_hub():
    stream.subscribe(hub.broadcast)
    aggregator.subscribe(hub.broadcast)
    alert_engine.subscribe(hub.broadcast)


async def stop_hub():
    stream.unsubscribe(hub.broadcast)
    aggregator.unsubscribe(hub.broadcast)
    alert_engine.unsubscribe(hub.broadcast)
