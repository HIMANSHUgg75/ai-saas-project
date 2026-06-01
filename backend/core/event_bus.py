# https://chatgpt.com/c/6a0f4e19-5adc-83e8-b80d-c6d302aea608
# https://chatgpt.com/c/6a0f4e19-5adc-83e8-b80d-c6d302aea608
"""
core/event_bus.py
=================
In-memory pub/sub event bus — the Kafka/RabbitMQ analog of this teaching app.

Concepts demonstrated:
  - Observer pattern
  - Asynchronous event-driven architecture
  - Decoupling of producers from consumers
  - Bounded ring-buffer for replay (poor-man's topic log)
"""
from __future__ import annotations

import asyncio
import logging
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Awaitable, Callable, Deque, Dict, List

from .interfaces import IEventBus

log = logging.getLogger("event_bus")

Handler = Callable[[dict], Awaitable[None]]


class InMemoryEventBus(IEventBus):
    """Single-process pub/sub. Fan-out is async-safe."""

    def __init__(self, history_size: int = 200) -> None:
        self._subs: Dict[str, List[Handler]] = defaultdict(list)
        self._history: Deque[dict] = deque(maxlen=history_size)

    def subscribe(self, topic: str, handler: Handler) -> None:
        self._subs[topic].append(handler)
        log.info("subscribed handler=%s topic=%s", handler.__name__, topic)

    async def publish(self, topic: str, payload: dict) -> None:
        event = {
            "topic": topic,
            "payload": payload,
            "ts": datetime.now(timezone.utc).isoformat(),
        }
        self._history.append(event)
        log.info("event published topic=%s", topic)

        # WS broadcast (lazy import to avoid cycles)
        try:
            from .ws_manager import ws_manager
            ws_manager.fanout({"type": "event", "data": event})
        except Exception:  # noqa: BLE001
            pass

        # Fan-out — fire handlers concurrently, never block the producer.
        handlers = list(self._subs.get(topic, []))
        if handlers:
            asyncio.gather(
                *(self._safe_invoke(h, payload) for h in handlers),
                return_exceptions=True,
            )

    async def _safe_invoke(self, handler: Handler, payload: dict) -> None:
        try:
            await handler(payload)
        except Exception as exc:  # noqa: BLE001
            log.exception("handler error handler=%s err=%s", handler.__name__, exc)

    def recent(self, limit: int = 100) -> List[dict]:
        # newest first
        items = list(self._history)[-limit:]
        items.reverse()
        return items


# Singleton — every service imports the same bus.
event_bus = InMemoryEventBus()

# https://www.perplexity.ai/search/5f677356-eab9-4ee4-b671-499bc9679212
# https://www.perplexity.ai/search/5f677356-eab9-4ee4-b671-499bc9679212 
# https://claude.ai/chat/2e383047-6563-4060-87bd-38fae00dd6da 
# https://claude.ai/chat/2e383047-6563-4060-87bd-38fae00dd6da 
# humans do not understand this as they fo not give time relating with real companies 

# The bus broadcasts to ALL subscribers. can u please give me an example of this which is used in systems
# A common real‑world example of a bus that broadcasts to all subscribers is a CAN bus in a car.

# Example: CAN bus in a modern car

# In a vehicle, the CAN (Controller Area Network) bus is a shared communication line that all electronic control units (ECUs) are connected to, such as:

# Engine ECU

# Transmission ECU

# ABS/brake module

# Instrument cluster

# Air‑bag control unit

# When, for instance, the engine ECU broadcasts a message like “engine RPM = 2500” on the CAN bus, all nodes on that bus receive the message, but:

# Only the instrument cluster uses it to update the tachometer.

# Other ECUs may ignore it or use it only if they are “subscribed” to that particular message ID.

# This is exactly the “bus broadcasts to ALL subscribers” pattern:

# One sender, many listeners.

# Each listener decides whether to act on the message.

# Would you like a simpler software‑only example (like an event bus in a microservice system)?

# yes please
# A simple software example is an event bus or message bus in a microservices system.

# Example: Order‑processing system

# Imagine a system with:

# OrderService (creates orders)

# InventoryService (updates stock)

# NotificationService (sends emails)

# AnalyticsService (tracks metrics)

# When a user places an order:

# OrderService publishes an event to the bus:

# Event: OrderCreated(orderId=123, amount=999)

# The bus broadcasts this event to all services that are subscribed to OrderCreated events.

# Each subscriber decides what to do:

# InventoryService reserves/updates stock.

# NotificationService sends a confirmation email.

# AnalyticsService logs the order for dashboards.

# In this model:

# The bus sends the same message to all subscribers.

# Each service only cares about events it “subscribes” to; others simply ignore them.

# This is a clean, general pattern for “the bus broadcasts to ALL subscribers” in distributed systems.


