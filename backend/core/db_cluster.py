"""
core/db_cluster.py
==================
Simulated MongoDB cluster used for the sharding / replica-set visualisation.

Topology:
    3 shards.   Each shard = 1 PRIMARY + 2 REPLICAS.
    A document is routed to a shard by `hash(shard_key) % 3`.
    WRITE  -> goes to the shard's PRIMARY.
    READ   -> may go to any replica in the shard (round-robin).

We don't actually shard Mongo here — we just *describe* the routing and
emit per-op events so the frontend can animate the cluster.
"""
from __future__ import annotations

import hashlib
import time
from collections import deque
from typing import Deque, Dict, List


NUM_SHARDS = 3
REPLICAS_PER_SHARD = 2  # 1 primary + 2 replicas


def _shard_for(key: str) -> int:
    h = hashlib.md5(key.encode("utf-8")).hexdigest()
    return int(h, 16) % NUM_SHARDS


class DBCluster:
    def __init__(self) -> None:
        # shape: { 0: {"primary": "shard0-p0", "replicas": ["shard0-r0","shard0-r1"]} ... }
        self.topology: Dict[int, Dict] = {
            i: {
                "shard": i,
                "primary": f"shard{i}-primary",
                "replicas": [f"shard{i}-replica{j}" for j in range(REPLICAS_PER_SHARD)],
            }
            for i in range(NUM_SHARDS)
        }
        self._ops: Deque[dict] = deque(maxlen=80)
        self._rr: Dict[int, int] = {i: 0 for i in range(NUM_SHARDS)}  # round-robin replica idx
        # per-node counters
        self._counters: Dict[str, dict] = {}
        for s in self.topology.values():
            self._counters[s["primary"]] = {"reads": 0, "writes": 0}
            for r in s["replicas"]:
                self._counters[r] = {"reads": 0, "writes": 0}

    # ------------------------------------------------------------------
    def route(self, key: str, op: str) -> dict:
        """Return the node that this op would hit (primary for writes,
        round-robin replica for reads)."""
        shard = _shard_for(key)
        info = self.topology[shard]
        if op == "write":
            node = info["primary"]
        else:
            idx = self._rr[shard] % len(info["replicas"])
            self._rr[shard] = (self._rr[shard] + 1) % len(info["replicas"])
            node = info["replicas"][idx]
        return {"shard": shard, "node": node}

    def record_op(self, op: str, key: str, collection: str) -> dict:
        """Called by repositories. Returns the routing decision dict so
        the caller can attach it to a Trace span if it wants."""
        decision = self.route(key, op)
        self._counters[decision["node"]][f"{op}s"] += 1
        record = {
            "shard": decision["shard"],
            "node": decision["node"],
            "op": op,
            "collection": collection,
            "key": key[:24],
            "ts": time.time(),
        }
        self._ops.append(record)

        # broadcast over WS (lazy import to avoid cycles)
        try:
            from core.ws_manager import ws_manager
            ws_manager.fanout({"type": "db", "data": record})
        except Exception:  # noqa: BLE001
            pass
        return decision

    # ------------------------------------------------------------------
    def snapshot(self) -> dict:
        shards: List[dict] = []
        for s in self.topology.values():
            shards.append({
                "shard": s["shard"],
                "primary": {"id": s["primary"], **self._counters[s["primary"]]},
                "replicas": [
                    {"id": r, **self._counters[r]} for r in s["replicas"]
                ],
            })
        return {"shards": shards, "recent_ops": list(self._ops)[-30:][::-1]}


db_cluster = DBCluster()

# https://chatgpt.com/c/6a1437d7-2c54-8320-a049-ca8597ad96c9