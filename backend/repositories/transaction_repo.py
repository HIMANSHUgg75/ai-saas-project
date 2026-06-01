"""
repositories/transaction_repo.py
================================
MongoTransactionRepository — owns the `transactions` collection.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, List, Optional

from motor.motor_asyncio import AsyncIOMotorDatabase

from core.db_cluster import db_cluster
from core.interfaces import IRepository


class MongoTransactionRepository(IRepository[dict]):
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.col = db.transactions

    async def get(self, id: str) -> Optional[dict]:
        db_cluster.record_op("read", id, "transactions")
        return await self.col.find_one({"id": id}, {"_id": 0})

    async def list(self, **filters: Any) -> List[dict]:
        db_cluster.record_op("read", str(filters), "transactions")
        cursor = self.col.find(filters or {}, {"_id": 0}).sort("created_at", -1).limit(200)
        return [d async for d in cursor]

    async def list_for_account(self, account_id: str) -> List[dict]:
        db_cluster.record_op("read", account_id, "transactions")
        cursor = self.col.find(
            {"$or": [{"from_account": account_id}, {"to_account": account_id}]},
            {"_id": 0},
        ).sort("created_at", -1).limit(200)
        return [d async for d in cursor]

    async def create(self, entity: dict) -> dict:
        entity = {
            **entity,
            "id": uuid.uuid4().hex,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        db_cluster.record_op("write", entity["id"], "transactions")
        await self.col.insert_one(entity)
        entity.pop("_id", None)
        return entity

    async def update(self, id: str, patch: dict) -> Optional[dict]:
        db_cluster.record_op("write", id, "transactions")
        await self.col.update_one({"id": id}, {"$set": patch})
        return await self.get(id)

    async def delete(self, id: str) -> bool:
        db_cluster.record_op("write", id, "transactions")
        r = await self.col.delete_one({"id": id})
        return r.deleted_count > 0

# https://chatgpt.com/c/6a148e2d-c0c8-8320-a98b-98e32ee8469fhttps://chatgpt.com/c/6a148e2d-c0c8-8320-a98b-98e32ee8469f
# https://claude.ai/chat/4c8a1af5-b7d1-407c-97d1-5839df5f4ad2 


