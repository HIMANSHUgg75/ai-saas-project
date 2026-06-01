"""
services/notifications_service.py
=================================
Subscribes to several topics and "sends notifications" (just appends to
an in-memory ring buffer that the frontend can read).
"""
from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from typing import Deque

from core.event_bus import event_bus
from core.interfaces import BaseService


class NotificationsService(BaseService):
    name = "notifications"

    def __init__(self) -> None:
        super().__init__()
        self._outbox: Deque[dict] = deque(maxlen=200)
        event_bus.subscribe("TransactionCreated", self._on_transaction)
        event_bus.subscribe("AccountOpened", self._on_account_opened)
        event_bus.subscribe("FraudFlagged", self._on_fraud)

    async def health(self) -> dict:
        return {"service": self.name, "ok": True, "sent": len(self._outbox)}

    async def _emit(self, kind: str, message: str) -> None:
        self._outbox.append({
            "kind": kind,
            "message": message,
            "ts": datetime.now(timezone.utc).isoformat(),
        })

    async def _on_transaction(self, p: dict) -> None:
        await self._emit("transfer", f"Transfer of ${p['amount']} completed.")

    async def _on_account_opened(self, p: dict) -> None:
        await self._emit("account", f"New account opened (balance ${p['balance']}).")

    async def _on_fraud(self, p: dict) -> None:
        await self._emit("fraud", f"Fraud alert on tx {p['transaction_id']}: {p['reason']}")

    def outbox(self, limit: int = 50) -> list[dict]:
        return list(self._outbox)[-limit:][::-1]


# https://chatgpt.com/c/6a1437d7-2c54-8320-a049-ca8597ad96c9