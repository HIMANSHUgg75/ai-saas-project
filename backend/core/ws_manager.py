"""
core/ws_manager.py
==================
Tiny WebSocket connection-pool + broadcast helper.

The frontend opens ONE socket to /api/ws/stream and receives a stream of
JSON messages, each shaped:

    {"type": "event", "data": {topic, payload, ts}}     # event-bus events
    {"type": "trace", "trace": {id, spans:[...]}}       # distributed trace
    {"type": "db",    "data": {shard, op, key, ts}}     # db shard activity

Replaces the 2-second HTTP polling the dashboard used to do.
"""
from __future__ import annotations

import asyncio
import logging
from typing import List

from fastapi import WebSocket

log = logging.getLogger("ws_manager")


class WSManager:
    def __init__(self) -> None:
        self._clients: List[WebSocket] = []
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._clients.append(ws)
        log.info("ws client connected (total=%d)", len(self._clients))

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            if ws in self._clients:
                self._clients.remove(ws)
        log.info("ws client disconnected (total=%d)", len(self._clients))

    async def broadcast(self, message: dict) -> None:
        """Fire-and-forget broadcast to every connected client."""
        if not self._clients:
            return
        # snapshot first so we can modify the list while iterating
        clients = list(self._clients)
        dead: list[WebSocket] = []
        for c in clients:
            try:
                await c.send_json(message)
            except Exception:  # noqa: BLE001
                dead.append(c)
        if dead:
            async with self._lock:
                for d in dead:
                    if d in self._clients:
                        self._clients.remove(d)

    def fanout(self, message: dict) -> None:
        """Schedule a broadcast from sync context (without awaiting)."""
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            return
        if loop.is_running():
            loop.create_task(self.broadcast(message))

    def client_count(self) -> int:
        return len(self._clients)


ws_manager = WSManager()


# if a send fails (browser closed, network dropped), mark that client as dead 
# Fire-and-Forget:
# https://claude.ai/chat/ea6f6ebe-39e8-4260-8d40-fb2eccfa09a1 
