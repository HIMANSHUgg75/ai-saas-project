"""
core/interfaces.py
==================
Abstract interfaces & base classes for the simulated microservices.

This is where the Software-Architect concepts of:
  - Abstraction
  - Inheritance / Polymorphism
  - Dependency Inversion (depend on interfaces, not concretions)
live in this codebase.

Every concrete service in /services and every concrete repository in
/repositories implements one of the abstract classes defined here.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Awaitable, Callable, Generic, List, Optional, TypeVar


# ---------------------------------------------------------------------------
# Repository pattern  (Dependency Inversion: services depend on IRepository,
# never on Mongo/SQL directly. Swap implementations freely.)
# ---------------------------------------------------------------------------
T = TypeVar("T")


class IRepository(ABC, Generic[T]):
    """Generic CRUD contract for any persistence backend."""

    @abstractmethod
    async def get(self, id: str) -> Optional[T]: ...

    @abstractmethod
    async def list(self, **filters: Any) -> List[T]: ...

    @abstractmethod
    async def create(self, entity: T) -> T: ...

    @abstractmethod
    async def update(self, id: str, patch: dict) -> Optional[T]: ...

    @abstractmethod
    async def delete(self, id: str) -> bool: ...


# ---------------------------------------------------------------------------
# Event Bus  (Observer / pub-sub — backbone of event-driven architecture.)
# ---------------------------------------------------------------------------
class IEventBus(ABC):
    @abstractmethod
    async def publish(self, topic: str, payload: dict) -> None: ...

    @abstractmethod
    def subscribe(
        self, topic: str, handler: Callable[[dict], Awaitable[None]]
    ) -> None: ...

    @abstractmethod
    def recent(self, limit: int = 100) -> List[dict]: ...


# ---------------------------------------------------------------------------
# Cache  (Strategy pattern — same contract, swappable implementation.)
# ---------------------------------------------------------------------------
class ICache(ABC):
    @abstractmethod
    async def get(self, key: str) -> Optional[Any]: ...

    @abstractmethod
    async def set(self, key: str, value: Any, ttl: int = 60) -> None: ...

    @abstractmethod
    async def invalidate(self, key: str) -> None: ...

    @abstractmethod
    def stats(self) -> dict: ...


# ---------------------------------------------------------------------------
# Service base class
# Every "microservice" inherits this. It gives us:
#   - a name (used in tracing + service registry)
#   - a circuit-breaker hook
#   - a telemetry hook
# ---------------------------------------------------------------------------
class BaseService(ABC):
    """Abstract base for every simulated microservice."""

    name: str = "base"

    def __init__(self) -> None:
        if not self.name or self.name == "base":
            raise ValueError(f"{type(self).__name__} must set a unique `name`")

    @abstractmethod
    async def health(self) -> dict:
        """Return service health snapshot — used by /api/system/services."""
        ...


# 1. from __future__ import annotations
# Role:
# This is a future import that changes how Python handles type annotations.

# Why it's needed here:
# Without this, when you write things like List[T], Optional[T], or IRepository[User], Python tries to evaluate them immediately at runtime.
# With from __future__ import annotations, all type hints are stored as strings (postponed evaluation). This prevents errors with forward references and improves performance.

# Benefits in this file:

# Allows using Generic[T] cleanly.
# Makes the code compatible with older Python versions (3.7+).
# Cleaner code when defining abstract interfaces that might reference types defined later.

# Modern Note: In Python 3.10+, this is no longer always required, but it's still considered best practice in many codebases, especially libraries and large projects.

