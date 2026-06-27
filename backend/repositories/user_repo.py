"""
repositories/user_repo.py
=========================
Concrete MongoUserRepository implementing IRepository[User].

Demonstrates: Repository pattern, Dependency Inversion.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, List, Optional

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from core.interfaces import IRepository


class MongoUserRepository(IRepository[dict]):
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.db = db
        self.col = db.users

    async def get(self, id: str) -> Optional[dict]:
        try:
            doc = await self.col.find_one({"_id": ObjectId(id)})
        except Exception:
            return None
        return self._serialize(doc) if doc else None

    async def get_by_email(self, email: str) -> Optional[dict]:
        doc = await self.col.find_one({"email": email.lower()})
        return self._serialize(doc) if doc else None

    async def list(self, **filters: Any) -> List[dict]:
        cursor = self.col.find(filters or {})
        return [self._serialize(d) async for d in cursor]

    async def create(self, entity: dict) -> dict:
        entity = {**entity, "email": entity["email"].lower()}
        entity.setdefault("created_at", datetime.now(timezone.utc).isoformat())
        result = await self.col.insert_one(entity)
        entity["_id"] = str(result.inserted_id)
        entity.pop("password_hash", None)
        return entity

    async def update(self, id: str, patch: dict) -> Optional[dict]:
        await self.col.update_one({"_id": ObjectId(id)}, {"$set": patch})
        return await self.get(id)

    async def delete(self, id: str) -> bool:
        r = await self.col.delete_one({"_id": ObjectId(id)})
        return r.deleted_count > 0

    @staticmethod
    def _serialize(doc: dict) -> dict:
        out = {**doc, "_id": str(doc["_id"])}
        out.pop("password_hash", None)
        return out

# https://chat.deepseek.com/a/chat/s/e52045d0-a4e9-433e-af37-dad815756013


# AuthContext (top) -> only source of auth state in this component.
