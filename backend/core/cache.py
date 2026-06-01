# https://www.perplexity.ai/search/2576b727-1a9d-4c36-a16f-cbbc9e76f975
# https://chatgpt.com/c/6a0f4e19-5adc-83e8-b80d-c6d302aea608
# https://chat.deepseek.com/a/chat/s/ab6a1e04-4bb6-409d-a4ef-2df7392f9c8f

"""
core/cache.py
=============
In-memory cache with TTL — the Redis analog.

Concepts demonstrated:
  - Cache-aside pattern
  - TTL eviction
  - Hit / miss telemetry (visible on the dashboard)
"""
from __future__ import annotations

import time
from typing import Any, Dict, Optional

from .interfaces import ICache


class InMemoryCache(ICache):
    def __init__(self) -> None:
        self._store: Dict[str, tuple[float, Any]] = {}
        self._hits = 0
        self._misses = 0

    async def get(self, key: str) -> Optional[Any]:
        rec = self._store.get(key)
        if rec is None:
            self._misses += 1
            return None
        expires_at, value = rec
        if expires_at < time.time():
            self._store.pop(key, None)
            self._misses += 1
            return None
        self._hits += 1
        return value

    async def set(self, key: str, value: Any, ttl: int = 60) -> None:
        self._store[key] = (time.time() + ttl, value)

    async def invalidate(self, key: str) -> None:
        self._store.pop(key, None)

    def stats(self) -> dict:
        total = self._hits + self._misses
        ratio = (self._hits / total) if total else 0.0
        return {
            "hits": self._hits,
            "misses": self._misses,
            "keys": len(self._store),
            "hit_ratio": round(ratio, 3),
        }


cache = InMemoryCache()



#  https://claude.ai/chat/2e383047-6563-4060-87bd-38fae00dd6da
# overwhelmed -> In tech or systems, you might hear “the server was overwhelmed by traffic” → it got too many requests at once and couldn’t handle them all.
# https://chatgpt.com/c/6a0f4e19-5adc-83e8-b80d-c6d302aea608

# https://chatgpt.com/c/6a0f4e19-5adc-83e8-b80d-c6d302aea608 
# https://chatgpt.com/c/6a0f4e19-5adc-83e8-b80d-c6d302aea608
# network blip -> a small temportary network interrrunption or problem 
# Example:
# brief internet hiccup
# packet loss
# short delay between servers
# Usually lasts only:
# milliseconds
# seconds
# then network becomes normal again

