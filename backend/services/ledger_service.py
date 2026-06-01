"""
services/ledger_service.py
==========================
Append-only ledger. Double-entry: every transfer creates one DEBIT entry
on the source account and one CREDIT entry on the destination.
"""
from __future__ import annotations

from core.interfaces import BaseService
from repositories.ledger_repo import MongoLedgerRepository


class LedgerService(BaseService):
    name = "ledger"

    def __init__(self, repo: MongoLedgerRepository) -> None:
        super().__init__()
        self.repo = repo

    async def health(self) -> dict:
        return {"service": self.name, "ok": True}

    async def record_transfer(self, tx: dict) -> None:
        await self.repo.create({
            "transaction_id": tx["id"],
            "account_id": tx["from_account"],
            "type": "debit",
            "amount": tx["amount"],
            "currency": tx["currency"],
        })
        await self.repo.create({
            "transaction_id": tx["id"],
            "account_id": tx["to_account"],
            "type": "credit",
            "amount": tx["amount"],
            "currency": tx["currency"],
        })

    async def list(self) -> list[dict]:
        return await self.repo.list()


# https://www.perplexity.ai/search/dd712009-27d7-4708-b55e-e0baf7652feb?preview=1 
# https://chatgpt.com/c/6a1437d7-2c54-8320-a049-ca8597ad96c9