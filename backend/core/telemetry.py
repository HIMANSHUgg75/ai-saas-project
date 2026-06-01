"""
core/telemetry.py
=================
Per-service request counters, error counters and rolling latency stats.
Powers the Service Health Panel + dashboard metrics on the frontend.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Deque, Dict


class Telemetry:
    def __init__(self, window: int = 100) -> None:
        self.window = window
        self._counts: Dict[str, int] = defaultdict(int)
        self._errors: Dict[str, int] = defaultdict(int)
        self._latencies: Dict[str, Deque[float]] = defaultdict(
            lambda: deque(maxlen=self.window)
        )
        self._started_at = time.time()

    def record(self, service: str, latency_ms: float, error: bool = False) -> None:
        self._counts[service] += 1
        self._latencies[service].append(latency_ms)
        if error:
            self._errors[service] += 1

    def snapshot(self, service: str) -> dict:
        lat = list(self._latencies.get(service, []))
        avg = round(sum(lat) / len(lat), 2) if lat else 0.0
        p95 = round(sorted(lat)[int(len(lat) * 0.95) - 1], 2) if len(lat) >= 5 else avg
        return {
            "requests": self._counts.get(service, 0),
            "errors": self._errors.get(service, 0),
            "avg_latency_ms": avg,
            "p95_latency_ms": p95,
        }

    def global_snapshot(self) -> dict:
        uptime = round(time.time() - self._started_at, 1)
        total_req = sum(self._counts.values())
        total_err = sum(self._errors.values())
        rps = round(total_req / uptime, 2) if uptime > 0 else 0.0
        return {
            "uptime_s": uptime,
            "total_requests": total_req,
            "total_errors": total_err,
            "rps": rps,
        }


telemetry = Telemetry()

# https://chat.deepseek.com/a/chat/s/9378c2b6-ef92-4eb0-8c4a-a59aeb11137c
# This is the eyes and ears of your observability system — if you can't measure it, you can't fix it. 
