"""
core/trace.py
=============
A tiny "distributed-trace" collector. Each gateway-request gets one
`Trace` instance that is mutated as the request hops through services.
The completed trace is returned to the frontend so it can animate
packets along the exact path the request followed.
"""
from __future__ import annotations

import time
import uuid
from typing import List


class Span:
    __slots__ = ("service", "op", "start", "ms", "status", "note")

    def __init__(self, service: str, op: str, status: str = "ok", note: str = "") -> None:
        self.service = service
        self.op = op
        self.start = time.time()
        self.ms: float = 0.0
        self.status = status
        self.note = note

    def finish(self, status: str = "ok", note: str = "") -> None:
        self.ms = round((time.time() - self.start) * 1000, 2)
        self.status = status
        if note:
            self.note = note

    def to_dict(self) -> dict:
        return {
            "service": self.service,
            "op": self.op,
            "ms": self.ms,
            "status": self.status,
            "note": self.note,
        }


class Trace:
    def __init__(self) -> None:
        self.id = uuid.uuid4().hex[:8]
        self.spans: List[Span] = []

    def span(self, service: str, op: str) -> Span:
        s = Span(service, op)
        self.spans.append(s)
        return s

    def add(self, service: str, op: str, status: str = "ok", note: str = "") -> None:
        s = Span(service, op, status, note)
        s.finish(status, note)
        self.spans.append(s)

    def to_dict(self) -> dict:
        return {"id": self.id, "spans": [s.to_dict() for s in self.spans]}



# https://chatgpt.com/c/6a1437d7-2c54-8320-a049-ca8597ad96c9. 
