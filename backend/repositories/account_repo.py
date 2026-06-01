"""
repositories/account_repo.py
============================
MongoAccountRepository — owns the `accounts` collection.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, List, Optional

from motor.motor_asyncio import AsyncIOMotorDatabase

from core.db_cluster import db_cluster
from core.interfaces import IRepository


class MongoAccountRepository(IRepository[dict]):
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.col = db.accounts

    async def get(self, id: str) -> Optional[dict]:
        db_cluster.record_op("read", id, "accounts")
        return await self.col.find_one({"id": id}, {"_id": 0})

    async def list(self, **filters: Any) -> List[dict]:
        db_cluster.record_op("read", str(filters), "accounts")
        cursor = self.col.find(filters or {}, {"_id": 0})
        return [d async for d in cursor]

    async def list_for_user(self, owner_id: str) -> List[dict]:
        return await self.list(owner_id=owner_id)

    async def create(self, entity: dict) -> dict:
        entity = {
            **entity,
            "id": uuid.uuid4().hex,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        db_cluster.record_op("write", entity["id"], "accounts")
        await self.col.insert_one(entity)
        entity.pop("_id", None)
        return entity

    async def update(self, id: str, patch: dict) -> Optional[dict]:
        db_cluster.record_op("write", id, "accounts")
        await self.col.update_one({"id": id}, {"$set": patch})
        return await self.get(id)

    async def adjust_balance(self, id: str, delta: float) -> Optional[dict]:
        db_cluster.record_op("write", id, "accounts")
        await self.col.update_one({"id": id}, {"$inc": {"balance": delta}})
        return await self.get(id)

    async def delete(self, id: str) -> bool:
        db_cluster.record_op("write", id, "accounts")
        r = await self.col.delete_one({"id": id})
        return r.deleted_count > 0

# https://claude.ai/chat/2e383047-6563-4060-87bd-38fae00dd6da
# https://chatgpt.com/c/6a1319e1-9524-8322-9992-295d6bdff82a 
# https://chat.deepseek.com/a/chat/s/f17cbfcf-2317-46d0-bddd-7854816271bb
# open bolt for animated explanation 
# https://bolt.new/p/67137990
