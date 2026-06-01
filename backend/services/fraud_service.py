"""
services/fraud_service.py
=========================
Fraud-detection microservice. Subscribes to the TransactionCreated event
and flags transactions over a threshold. This shows event-driven async
processing (the user's HTTP call doesn't wait for fraud-check to finish).
"""
from __future__ import annotations

from core.event_bus import event_bus
from core.interfaces import BaseService

FRAUD_THRESHOLD = 5000.0


class FraudService(BaseService):
    name = "fraud"

    def __init__(self) -> None:
        super().__init__()
        self._flagged: list[dict] = []
        event_bus.subscribe("TransactionCreated", self._on_transaction)

    async def health(self) -> dict:
        return {"service": self.name, "ok": True, "flagged_count": len(self._flagged)}

    async def _on_transaction(self, payload: dict) -> None:
        if float(payload.get("amount", 0)) >= FRAUD_THRESHOLD:
            self._flagged.append(payload)
            await event_bus.publish("FraudFlagged", {
                "transaction_id": payload["transaction_id"],
                "reason": f"amount >= {FRAUD_THRESHOLD}",
            })

    def flagged(self) -> list[dict]:
        return list(self._flagged)


# https://claude.ai/chat/2e383047-6563-4060-87bd-38fae00dd6da
# https://chatgpt.com/c/6a1437d7-2c54-8320-a049-ca8597ad96c9
