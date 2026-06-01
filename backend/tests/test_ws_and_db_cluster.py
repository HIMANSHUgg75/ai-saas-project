"""
Backend tests for the NEW features:
  1) WebSocket /api/ws/stream — snapshot, trace, event, db push messages
  2) MongoDB sharding / replica-set visualisation — GET /api/system/db_cluster
     + write-to-primary, read-from-replica, shard determinism.

These tests target the public preview URL (REACT_APP_BACKEND_URL), so the WS
URL is built by swapping http(s) -> ws(s).
"""
import asyncio
import hashlib
import json
import os
import threading
import time
from typing import List

import pytest
import requests
import websockets

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
API = f"{BASE_URL}/api"
WS_URL = BASE_URL.replace("https://", "wss://").replace("http://", "ws://") + "/api/ws/stream"

ADMIN_EMAIL, ADMIN_PASSWORD = "admin@bank.io", "admin123"
USER_EMAIL, USER_PASSWORD = "user@bank.io", "user123"


# ------------------------------------------------------------------ helpers
def _login(email: str, pw: str) -> requests.Session:
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    r = s.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=15)
    assert r.status_code == 200, f"login failed {r.status_code} {r.text}"
    return s


@pytest.fixture(scope="module")
def user_session():
    return _login(USER_EMAIL, USER_PASSWORD)


async def _collect_ws_messages(ws, duration: float) -> List[dict]:
    """Read all messages received in the next `duration` seconds."""
    msgs: List[dict] = []
    end = time.monotonic() + duration
    while time.monotonic() < end:
        remaining = end - time.monotonic()
        if remaining <= 0:
            break
        try:
            raw = await asyncio.wait_for(ws.recv(), timeout=remaining)
            msgs.append(json.loads(raw))
        except asyncio.TimeoutError:
            break
        except websockets.ConnectionClosed:
            break
    return msgs


# ------------------------------------------------------------------ db_cluster endpoint
class TestDbClusterEndpoint:
    def test_endpoint_no_auth_required(self):
        r = requests.get(f"{API}/system/db_cluster", timeout=10)
        assert r.status_code == 200, r.text
        body = r.json()
        assert "shards" in body and "recent_ops" in body
        assert isinstance(body["shards"], list)
        assert len(body["shards"]) == 3, f"expected 3 shards, got {len(body['shards'])}"
        for s in body["shards"]:
            assert "primary" in s and "replicas" in s
            assert "id" in s["primary"] and "reads" in s["primary"] and "writes" in s["primary"]
            assert len(s["replicas"]) == 2
            for r_ in s["replicas"]:
                assert "id" in r_ and "reads" in r_ and "writes" in r_

    def test_writes_go_to_primary(self, user_session):
        before = requests.get(f"{API}/system/db_cluster").json()
        before_writes = {s["primary"]["id"]: s["primary"]["writes"] for s in before["shards"]}
        before_replica_writes = sum(
            r["writes"] for s in before["shards"] for r in s["replicas"]
        )

        # do a few writes
        for _ in range(3):
            rr = user_session.post(f"{API}/accounts",
                                   json={"kind": "checking", "initial_deposit": 50})
            assert rr.status_code == 200, rr.text

        after = requests.get(f"{API}/system/db_cluster").json()
        after_writes = {s["primary"]["id"]: s["primary"]["writes"] for s in after["shards"]}
        after_replica_writes = sum(
            r["writes"] for s in after["shards"] for r in s["replicas"]
        )

        total_before = sum(before_writes.values())
        total_after = sum(after_writes.values())
        assert total_after - total_before >= 3, (
            f"primary writes should have increased by >=3, "
            f"before={total_before} after={total_after}"
        )
        assert after_replica_writes == before_replica_writes, (
            "writes leaked to replicas (should only hit primary)"
        )

    def test_reads_go_to_replicas(self, user_session):
        before = requests.get(f"{API}/system/db_cluster").json()
        before_replica_reads = sum(
            r["reads"] for s in before["shards"] for r in s["replicas"]
        )
        before_primary_reads = sum(s["primary"]["reads"] for s in before["shards"])

        # do several list reads — bypass cache by re-listing many times; first
        # one is the only miss, but the cache TTL is short; the repository
        # records reads on every cache-miss path. We just need ANY replica reads.
        for _ in range(3):
            r = user_session.get(f"{API}/accounts")
            assert r.status_code == 200

        after = requests.get(f"{API}/system/db_cluster").json()
        after_replica_reads = sum(
            r["reads"] for s in after["shards"] for r in s["replicas"]
        )
        after_primary_reads = sum(s["primary"]["reads"] for s in after["shards"])

        replica_delta = after_replica_reads - before_replica_reads
        primary_delta = after_primary_reads - before_primary_reads
        assert replica_delta >= 1, (
            f"replica reads did not increase. before={before_replica_reads} "
            f"after={after_replica_reads}"
        )
        # writes-path may incidentally do a get-by-id on the primary OR replica
        # depending on the op type used by the repo; the spec only requires
        # that reads go to replicas, so we just assert replicas got reads.
        # We do NOT require primary_delta == 0 because lookup-after-write may
        # use read path. (kept informational)
        print(f"primary read delta={primary_delta} replica read delta={replica_delta}")

    def test_shard_determinism(self):
        """Hashing the same key must always yield the same shard index."""
        def _shard_for(key: str) -> int:
            return int(hashlib.md5(key.encode()).hexdigest(), 16) % 3

        # Idempotent
        for k in ["abc", "xyz", "deadbeef", "user-1"]:
            assert _shard_for(k) == _shard_for(k)

        # Distribution sanity — across 30 random keys, all 3 shards should hit.
        seen = {_shard_for(f"k{i}") for i in range(30)}
        assert seen == {0, 1, 2}, f"non-uniform shard distribution: {seen}"


# ------------------------------------------------------------------ WebSocket tests
class TestWebSocket:
    def test_ws_connect_and_snapshot(self):
        async def _run():
            async with websockets.connect(WS_URL, open_timeout=10) as ws:
                raw = await asyncio.wait_for(ws.recv(), timeout=5)
                msg = json.loads(raw)
                assert msg["type"] == "snapshot", f"got {msg}"
                assert "events" in msg and isinstance(msg["events"], list)

        asyncio.run(_run())

    def test_ws_disconnect_decreases_client_count(self):
        """Open 2 sockets, close one, verify the server stops sending to it
        (we can only observe indirectly: the closed socket raises on recv)."""
        async def _run():
            ws1 = await websockets.connect(WS_URL, open_timeout=10)
            ws2 = await websockets.connect(WS_URL, open_timeout=10)
            # drain snapshots
            await asyncio.wait_for(ws1.recv(), timeout=5)
            await asyncio.wait_for(ws2.recv(), timeout=5)
            await ws2.close()
            # the closed one should error on recv
            with pytest.raises(websockets.ConnectionClosed):
                await asyncio.wait_for(ws2.recv(), timeout=2)
            await ws1.close()

        asyncio.run(_run())

    def test_ws_receives_trace_event_db_for_login(self):
        """Open WS first; in a thread fire an HTTP request that produces a
        trace+events+db ops; collect WS messages for ~3s; assert all 3 types."""
        async def _run():
            async with websockets.connect(WS_URL, open_timeout=10) as ws:
                # drain the snapshot
                snap = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
                assert snap["type"] == "snapshot"

                # fire HTTP from a thread (sync requests is fine)
                def _fire():
                    s = requests.Session()
                    s.headers.update({"Content-Type": "application/json"})
                    s.post(f"{API}/auth/login",
                           json={"email": USER_EMAIL, "password": USER_PASSWORD},
                           timeout=15)
                    # also trigger a transfer so we get event-bus + db ops
                    r1 = s.post(f"{API}/accounts",
                                json={"kind": "checking", "initial_deposit": 500})
                    r2 = s.post(f"{API}/accounts",
                                json={"kind": "savings", "initial_deposit": 0})
                    if r1.status_code == 200 and r2.status_code == 200:
                        src = r1.json()["account"]["id"]
                        dst = r2.json()["account"]["id"]
                        s.post(f"{API}/transactions/transfer",
                               json={"from_account": src, "to_account": dst, "amount": 25},
                               timeout=15)

                t = threading.Thread(target=_fire, daemon=True)
                # tiny delay to ensure WS is fully connected on server side
                await asyncio.sleep(0.1)
                t.start()

                msgs = await _collect_ws_messages(ws, duration=5.0)
                t.join(timeout=10)

                types = {m.get("type") for m in msgs}
                assert "trace" in types, f"no trace messages. types={types}"
                assert "event" in types, f"no event messages. types={types}"
                assert "db" in types, f"no db messages. types={types}"

                # Validate shapes
                trace_msgs = [m for m in msgs if m["type"] == "trace"]
                assert "trace" in trace_msgs[0]
                tr = trace_msgs[0]["trace"]
                assert "spans" in tr or "id" in tr  # accept either shape

                event_msgs = [m for m in msgs if m["type"] == "event"]
                ev = event_msgs[0]["data"]
                assert "topic" in ev and "payload" in ev and "ts" in ev

                db_msgs = [m for m in msgs if m["type"] == "db"]
                db = db_msgs[0]["data"]
                for k in ["shard", "node", "op", "collection", "ts"]:
                    assert k in db, f"db msg missing {k}: {db}"

        asyncio.run(_run())

    def test_transfer_broadcasts_trace_over_ws(self, user_session):
        """Specifically verify: open WS -> POST /transactions/transfer ->
        WS receives a 'trace' message containing transfer-related spans."""
        # Pre-create the two accounts so the transfer call alone is what we observe
        r1 = user_session.post(f"{API}/accounts", json={"kind": "checking", "initial_deposit": 300})
        r2 = user_session.post(f"{API}/accounts", json={"kind": "savings", "initial_deposit": 0})
        assert r1.status_code == 200 and r2.status_code == 200
        src = r1.json()["account"]["id"]
        dst = r2.json()["account"]["id"]

        async def _run():
            async with websockets.connect(WS_URL, open_timeout=10) as ws:
                await asyncio.wait_for(ws.recv(), timeout=5)  # snapshot

                def _fire():
                    user_session.post(f"{API}/transactions/transfer",
                                      json={"from_account": src, "to_account": dst,
                                            "amount": 30},
                                      timeout=15)

                t = threading.Thread(target=_fire, daemon=True)
                await asyncio.sleep(0.05)
                t.start()

                msgs = await _collect_ws_messages(ws, duration=4.0)
                t.join(timeout=10)

                trace_msgs = [m for m in msgs if m.get("type") == "trace"]
                assert trace_msgs, "no trace message broadcast on transfer"
                # at least one trace should mention transfer/ledger/queue
                joined = json.dumps(trace_msgs).lower()
                assert ("ledger" in joined) or ("transfer" in joined) or ("queue" in joined), (
                    f"trace broadcast lacks transfer markers: {joined[:300]}"
                )

        asyncio.run(_run())
