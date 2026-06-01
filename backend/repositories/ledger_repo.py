"""
repositories/ledger_repo.py
===========================
Append-only ledger (double-entry style). Once written, never updated.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, List, Optional

from motor.motor_asyncio import AsyncIOMotorDatabase

from core.db_cluster import db_cluster
from core.interfaces import IRepository


class MongoLedgerRepository(IRepository[dict]):
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.col = db.ledger

    async def get(self, id: str) -> Optional[dict]:
        db_cluster.record_op("read", id, "ledger")
        return await self.col.find_one({"id": id}, {"_id": 0})

    async def list(self, **filters: Any) -> List[dict]:
        db_cluster.record_op("read", str(filters), "ledger")
        cursor = self.col.find(filters or {}, {"_id": 0}).sort("created_at", -1).limit(200)
        return [d async for d in cursor]

    async def create(self, entity: dict) -> dict:
        entity = {
            **entity,
            "id": uuid.uuid4().hex,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        db_cluster.record_op("write", entity["id"], "ledger")
        await self.col.insert_one(entity)
        entity.pop("_id", None)
        return entity

    async def update(self, id: str, patch: dict) -> Optional[dict]:
        raise NotImplementedError("ledger is append-only")

    async def delete(self, id: str) -> bool:
        raise NotImplementedError("ledger is append-only")



# https://chatgpt.com/c/6a1437d7-2c54-8320-a049-ca8597ad96c9
# https://www.perplexity.ai/search/dd712009-27d7-4708-b55e-e0baf7652feb

