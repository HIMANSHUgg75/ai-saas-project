"""
core/service_registry.py
========================
Lightweight service-registry — tracks UP/DOWN/DEGRADED state of every
simulated microservice. Admin endpoints can flip a service to DOWN to
demonstrate graceful degradation and circuit-breaker activation.
"""

from __future__ import annotations

from enum import Enum
from typing import Dict, List


class ServiceStatus(str, Enum):
    UP = "up"
    DEGRADED = "degraded"
    DOWN = "down"


class ServiceRegistry:
    def __init__(self) -> None:
        self._statuses: Dict[str, ServiceStatus] = {}

    def register(self, name: str) -> None:
        self._statuses.setdefault(name, ServiceStatus.UP)

    def set(self, name: str, status: ServiceStatus) -> None:
        self._statuses[name] = status

    def get(self, name: str) -> ServiceStatus:
        return self._statuses.get(name, ServiceStatus.UP)

    def is_up(self, name: str) -> bool:
        return self._statuses.get(name, ServiceStatus.UP) is ServiceStatus.UP

    def all(self) -> List[dict]:
        return [
            {"service": name, "status": status.value}
            for name, status in self._statuses.items()
        ]


registry = ServiceRegistry()

# https://chatgpt.com/c/6a16a720-91a4-8324-91ae-00c4bcd66b5e
# https://claude.ai/chat/ea6f6ebe-39e8-4260-8d40-fb2eccfa09a1
# https://chatgpt.com/c/6a16a720-91a4-8324-91ae-00c4bcd66b5e 
# https://claude.ai/chat/ea6f6ebe-39e8-4260-8d40-fb2eccfa09a1


# https://claude.ai/chat/ea6f6ebe-39e8-4260-8d40-fb2eccfa09a1 
# https://chatgpt.com/c/6a16f243-21a4-8320-ba6f-d6efccb0863d 