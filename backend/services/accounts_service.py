"""
services/accounts_service.py
============================
Owns the Account aggregate. Demonstrates:
  - Cache-aside (Redis-like InMemoryCache)
  - Repository pattern (depends on IRepository)
  - Event publishing (AccountOpened)
"""
from __future__ import annotations

from fastapi import HTTPException

from core.cache import cache
from core.event_bus import event_bus
from core.interfaces import BaseService
from core.trace import Trace
from repositories.account_repo import MongoAccountRepository


class AccountsService(BaseService):
    name = "accounts"

    def __init__(self, repo: MongoAccountRepository) -> None:
        super().__init__()
        self.repo = repo

    async def health(self) -> dict:
        return {"service": self.name, "ok": True}

    # ------------------------------------------------------------------
    async def list_for_user(self, owner_id: str, trace: Trace) -> list[dict]:
        cache_key = f"accounts:owner:{owner_id}"

        # 1. cache lookup
        sp = trace.span("cache", "get")
        cached = await cache.get(cache_key)
        sp.finish("hit" if cached is not None else "miss")
        if cached is not None:
            return cached

        # 2. db lookup
        sp = trace.span("db", "find accounts")
        accounts = await self.repo.list_for_user(owner_id)
        sp.finish()

        # 3. populate cache
        sp = trace.span("cache", "set")
        await cache.set(cache_key, accounts, ttl=30)
        sp.finish()
        return accounts

    async def open_account(
        self, owner_id: str, owner_email: str, kind: str, initial_deposit: float, trace: Trace
    ) -> dict:
        if initial_deposit < 0:
            raise HTTPException(status_code=400, detail="Initial deposit must be non-negative")

        sp = trace.span("db", "insert account")
        account = await self.repo.create({
            "owner_id": owner_id,
            "owner_email": owner_email,
            "kind": kind,
            "balance": float(initial_deposit),
            "currency": "USD",
            "status": "active",
        })
        sp.finish()

        # invalidate cache
        sp = trace.span("cache", "invalidate")
        await cache.invalidate(f"accounts:owner:{owner_id}")
        sp.finish()

        # publish event
        sp = trace.span("queue", "publish AccountOpened")
        await event_bus.publish("AccountOpened", {
            "account_id": account["id"],
            "owner_id": owner_id,
            "balance": account["balance"],
        })
        sp.finish()
        return account

    async def get(self, account_id: str) -> dict | None:
        return await self.repo.get(account_id)

    async def adjust(self, account_id: str, delta: float) -> dict | None:
        result = await self.repo.adjust_balance(account_id, delta)
        if result:
            await cache.invalidate(f"accounts:owner:{result['owner_id']}")
        return result



# what is https://chat.deepseek.com/a/chat/s/f088c04d-b91f-45f7-8fa0-d3fc7f54b2a1https://chat.deepseek.com/a/chat/s/f088c04d-b91f-45f7-8fa0-d3fc7f54b2a1
# cache invalidate  
# ache-aside lookups and invalidation can u please explain in shortt and crisp

# https://claude.ai/chat/2a45713f-8677-4680-96ea-de5bac0ae31d
