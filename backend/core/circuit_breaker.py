"""
core/circuit_breaker.py
=======================
Classical 3-state circuit breaker (Closed -> Open -> Half-Open).

Concepts demonstrated:
  - Fault tolerance / bulkhead
  - Failure isolation in distributed systems
  - State machine
"""
from __future__ import annotations

import time
from enum import Enum
from typing import Dict


class BreakerState(str, Enum):
    CLOSED = "closed"        # everything fine, traffic flows
    OPEN = "open"            # too many failures, short-circuit
    HALF_OPEN = "half_open"  # tentative — let one request through


class CircuitBreaker:
    def __init__(
        self,
        name: str,
        failure_threshold: int = 3,
        reset_timeout: float = 10.0,
    ) -> None:
        self.name = name
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self.state: BreakerState = BreakerState.CLOSED
        self._failures: int = 0
        self._opened_at: float = 0.0

    # ------------------------------------------------------------------
    def allow(self) -> bool:
        """Should a request be allowed through?"""
        if self.state is BreakerState.OPEN:
            # if timeout passed -> probe with half-open
            if time.time() - self._opened_at >= self.reset_timeout:
                self.state = BreakerState.HALF_OPEN
                return True
            return False
        return True

    def record_success(self) -> None:
        self._failures = 0
        self.state = BreakerState.CLOSED

    def record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self.failure_threshold:
            self.state = BreakerState.OPEN
            self._opened_at = time.time()

    def force_open(self) -> None:
        self.state = BreakerState.OPEN
        self._opened_at = time.time()

    def force_close(self) -> None:
        self.state = BreakerState.CLOSED
        self._failures = 0

    def snapshot(self) -> dict:
        return {
            "name": self.name,
            "state": self.state.value,
            "failures": self._failures,
            "threshold": self.failure_threshold,
        }


class BreakerRegistry:
    """One breaker per service name."""

    def __init__(self) -> None:
        self._breakers: Dict[str, CircuitBreaker] = {}

    def get(self, name: str) -> CircuitBreaker:
        if name not in self._breakers:
            self._breakers[name] = CircuitBreaker(name)
        return self._breakers[name]

    def all(self) -> Dict[str, CircuitBreaker]:
        return self._breakers


breakers = BreakerRegistry()

# https://chat.deepseek.com/a/chat/s/ab6a1e04-4bb6-409d-a4ef-2df7392f9c8f
# https://chatgpt.com/c/6a0f4e19-5adc-83e8-b80d-c6d302aea608 