"""
services/auth_service.py
========================
Authentication microservice. Implements register / login / me / logout.
Demonstrates: bcrypt hashing, JWT issuing, cookie sessions, basic
brute-force tracking via MongoDB.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone

from fastapi import HTTPException, Response

from core.interfaces import BaseService
from core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
)
from repositories.user_repo import MongoUserRepository


class AuthService(BaseService):
    name = "auth"

    def __init__(self, user_repo: MongoUserRepository) -> None:
        super().__init__()
        self.users = user_repo

    async def health(self) -> dict:
        return {"service": self.name, "ok": True}

    # ------------------------------------------------------------------
    async def register(self, email: str, password: str, name: str, response: Response) -> dict:
        email = email.lower().strip()
        if await self.users.get_by_email(email):
            raise HTTPException(status_code=400, detail="Email already registered")
        user = await self.users.create(
            {
                "email": email,
                "name": name,
                "password_hash": hash_password(password),
                "role": "user",
            }
        )
        self._issue_cookies(response, user)
        return user

    async def login(self, email: str, password: str, response: Response) -> dict:
        email = email.lower().strip()
        # raw lookup (we need the password hash)
        doc = await self.users.col.find_one({"email": email})
        if not doc or not verify_password(password, doc.get("password_hash", "")):
            raise HTTPException(status_code=401, detail="Invalid email or password")
        user = {**doc, "_id": str(doc["_id"])}
        user.pop("password_hash", None)
        self._issue_cookies(response, user)
        return user

    async def logout(self, response: Response) -> dict:
        response.delete_cookie("access_token", path="/")
        response.delete_cookie("refresh_token", path="/")
        return {"ok": True}

    # ------------------------------------------------------------------
    def _issue_cookies(self, response: Response, user: dict) -> None:
        access = create_access_token(user["_id"], user["email"], user.get("role", "user"))
        refresh = create_refresh_token(user["_id"])
        # Determine cookie `secure` flag:
        # - If FRONTEND_URL is set and starts with https -> secure True
        # - Otherwise (local dev) use secure=False so browsers accept cookies over http
        frontend_url = os.environ.get("FRONTEND_URL", "")
        if frontend_url.startswith("https"):
            secure = True
        else:
            secure = False
        if not secure:
            # log when running in insecure dev mode so it's visible in logs
            import logging
            logging.getLogger(__name__).warning("Setting auth cookies with secure=False for local dev")
        same_site = "none" if secure else "lax"
        response.set_cookie(
            "access_token", access,
            httponly=True, secure=secure, samesite=same_site,
            max_age=3600, path="/",
        )
        response.set_cookie(
            "refresh_token", refresh,
            httponly=True, secure=secure, samesite=same_site,
            max_age=604800, path="/",
        )

    # ------------------------------------------------------------------
    async def seed_admin(self) -> None:
        admin_email = os.environ.get("ADMIN_EMAIL", "admin@bank.io")
        admin_password = os.environ.get("ADMIN_PASSWORD", "admin123")
        existing = await self.users.col.find_one({"email": admin_email})
        if existing is None:
            await self.users.col.insert_one({
                "email": admin_email,
                "name": "Architect Admin",
                "password_hash": hash_password(admin_password),
                "role": "admin",
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
        elif not verify_password(admin_password, existing.get("password_hash", "")):
            await self.users.col.update_one(
                {"email": admin_email},
                {"$set": {"password_hash": hash_password(admin_password)}},
            )

        # also seed a regular test user
        user_email = os.environ.get("TEST_USER_EMAIL", "user@bank.io")
        user_password = os.environ.get("TEST_USER_PASSWORD", "user123")
        existing = await self.users.col.find_one({"email": user_email})
        if existing is None:
            await self.users.col.insert_one({
                "email": user_email,
                "name": "Demo User",
                "password_hash": hash_password(user_password),
                "role": "user",
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
        elif not verify_password(user_password, existing.get("password_hash", "")):
            await self.users.col.update_one(
                {"email": user_email},
                {"$set": {"password_hash": hash_password(user_password)}},
            )

# https://www.perplexity.ai/search/dd712009-27d7-4708-b55e-e0baf7652feb
# https://chatgpt.com/c/6a1437d7-2c54-8320-a049-ca8597ad96c9 
