# ARCHITECTURE.md — File-by-file deep dive

This document walks every source file in the order you should read it.

## 1. Abstractions (start here)

### `backend/core/interfaces.py`
Holds every Abstract Base Class the rest of the backend depends on:

- `IRepository[T]` — generic CRUD: `get / list / create / update / delete`
- `IEventBus` — `publish / subscribe / recent`
- `ICache` — `get / set / invalidate / stats`
- `BaseService` — every microservice inherits this; gives it a unique `name` + `health()`

Why it's here: **Dependency Inversion**. Business code depends on these contracts, never on Mongo / Redis / Kafka directly. You can swap any concretion without touching services.

---

## 2. Cross-cutting building blocks (`backend/core/`)

### `event_bus.py` — `InMemoryEventBus`
Single-process pub/sub. Handlers run with `asyncio.gather`, isolated from each other. Every publish is also fanned out to WebSocket subscribers (`ws_manager.fanout`) so the frontend's live Event Log gets the topic in real time. A 200-item ring buffer makes `/api/system/events` instantly return history.

### `cache.py` — `InMemoryCache`
TTL cache with hits/misses counters. Used by `AccountsService.list_for_user()` to demo the **cache-aside** pattern.

### `circuit_breaker.py` — `CircuitBreaker` + `BreakerRegistry`
Classical 3-state state machine: `CLOSED` (normal) → `OPEN` (fail fast for N seconds) → `HALF_OPEN` (probe one request). One breaker per service. The gateway's `_call_service` consults the breaker before every downstream call.

### `service_registry.py` — `ServiceRegistry`
A dict from service-name → `UP | DEGRADED | DOWN`. Admins can flip a service to `DOWN` via the dashboard; the gateway then returns 503 for any call to it.

### `telemetry.py` — `Telemetry`
Per-service rolling counters: request count, error count, average + p95 latency. Powers the Service Health panel.

### `trace.py` — `Trace` / `Span`
Tiny "distributed-trace" collector. Each gateway endpoint creates a Trace, appends spans as the request hops through services, and returns the completed trace alongside the response. The frontend uses it to animate packets along the exact path the request followed.

### `security.py`
- `hash_password` / `verify_password` (bcrypt)
- `create_access_token` / `create_refresh_token` (PyJWT, HS256, 60-min access + 7-day refresh)
- FastAPI dependencies `get_current_user` (extracts JWT from httpOnly cookie or Bearer header) and `require_admin`

### `ws_manager.py` — `WSManager`
WebSocket connection pool + broadcaster. Sends JSON frames `{type, ...}` to every connected client. `fanout()` lets sync code (like `db_cluster.record_op`) schedule a broadcast.

### `db_cluster.py` — `DBCluster`
The sharding visualization brain. Topology: **3 shards × (1 primary + 2 replicas)**. `route(key, op)` decides which node a request hits using `md5(key) % 3`; writes go to the primary, reads round-robin across replicas. Every repository call to Mongo invokes `record_op(...)`, which (a) bumps the counter on that node and (b) emits a `{type:"db", ...}` packet over WebSocket so the live cluster widget can pulse the node.

---

## 3. Repositories (`backend/repositories/`)

Each class implements `IRepository` and owns one Mongo collection. They are the only files that mention `motor`.

- `user_repo.py` — `MongoUserRepository`. `get_by_email` is an extra helper for auth.
- `account_repo.py` — `MongoAccountRepository`. Adds `adjust_balance(id, delta)` for atomic increments via `$inc`.
- `transaction_repo.py` — `MongoTransactionRepository`. Indexed on `from_account` + `to_account`.
- `ledger_repo.py` — `MongoLedgerRepository`. `update` and `delete` deliberately raise — the ledger is **append-only**.

Every method calls `db_cluster.record_op(...)` so the dashboard sees live shard activity.

---

## 4. Services (`backend/services/`) — the simulated microservices

Each class extends `BaseService` (so it has a `name` + `health()`).

### `auth_service.py` — `AuthService`
- `register` — checks email uniqueness, hashes password, issues httpOnly cookies (access + refresh)
- `login` — verifies bcrypt hash, issues cookies
- `logout` — clears cookies
- `seed_admin` — runs on startup, idempotent. Creates admin + a demo user, rotates hashes if the `.env` password changed.

### `accounts_service.py` — `AccountsService`
- `list_for_user(owner_id)` — **cache-aside**: cache → fall through to DB → warm cache
- `open_account(owner, kind, deposit)` — writes account, invalidates cache, publishes `AccountOpened` event
- `adjust(account_id, delta)` — atomic balance change

### `transactions_service.py` — `TransactionsService`
The headline file. `transfer(from, to, amount)` is the **SAGA**:

```
load accounts → debit source (step 1) →
                credit destination (step 2) →
                persist transaction       →
                append ledger             →
                publish TransactionCreated → returns to caller
```

If step 2 fails, the **compensating action** refunds the source — the distributed-tx alternative to two-phase commit. The trace shows every step.

### `ledger_service.py` — `LedgerService`
`record_transfer(tx)` writes one DEBIT row on the source account and one CREDIT row on the destination. Double-entry.

### `fraud_service.py` — `FraudService`
On construction it subscribes to `TransactionCreated`. When the bus delivers an event with `amount ≥ 5000`, it pushes a `FraudFlagged` event back onto the bus.

### `notifications_service.py` — `NotificationsService`
Subscribes to `TransactionCreated`, `AccountOpened`, `FraudFlagged`. Appends rendered messages to an in-memory outbox the frontend shows on the System page.

---

## 5. The API Gateway (`backend/gateway/api_gateway.py`)

The **only** file that imports `fastapi.APIRouter`. Three responsibilities:

1. **Composition root** (`ServiceGraph`): instantiates every repository + service singleton and wires them.
2. **HTTP routing**: every endpoint under `/api/...`.
3. **Cross-cutting policies** in one helper, `_call_service`, that:
   - consults the circuit-breaker (`breakers.get(name).allow()`)
   - checks the service registry (`registry.is_up(name)`)
   - measures latency and reports to `telemetry`
   - records success / failure on the breaker
   - on failure, raises 503

A second helper, `_emit_trace`, broadcasts the finished trace over the WS so every connected dashboard sees the request animate.

---

## 6. Bootstrap (`backend/server.py`)

Boring & deliberate:
1. Load `.env` BEFORE anything else (so `os.environ` is populated)
2. Build the Mongo client
3. Build the `ServiceGraph`
4. Mount the gateway router under `/api`
5. Mount the WebSocket route at `/api/ws/stream`
6. On startup: create indexes, seed admin + demo user

---

## 7. Frontend (`frontend/src/`)

### `lib/api.js`
Axios instance with `withCredentials: true` (so httpOnly cookies travel) and a `formatApiError` helper that flattens FastAPI's error shape.

### `lib/ws.js`
Singleton WebSocket client. Auto-reconnects with exponential backoff. Topic-based subscriptions via `stream.on(type, handler)`. Used by `EventLog`, `TraceContext`, and `DBCluster`.

### `context/AuthContext.jsx`
React context. On mount calls `/api/auth/me` to detect existing session. Exposes `login / register / logout / refresh`.

### `context/TraceContext.jsx`
Source-of-truth for "the most recent trace". Two inputs: (a) explicit `playTrace(trace)` calls from components after a request, (b) WS-pushed traces. De-duplicates by `trace.id`.

### `components/ArchitectureCanvas.jsx`
The animated SVG diagram. Loads `/api/system/architecture` for topology. Subscribes to `TraceContext` and, when a trace arrives, spawns colored packets that travel along the edges of the path. Polls `/api/system/services` every 4s to color-code each node by status + circuit-breaker.

### `components/ServiceHealthPanel.jsx`
Per-service row with status dot, breaker state, RPS / errors / p95 latency. Admin sees toggle buttons (UP / DEGRADED / DOWN) that POST to `/api/system/services/{name}/toggle`.

### `components/EventLog.jsx`
Terminal-styled black panel. Connects to the WebSocket and renders every `{type:"event"}` packet as a green log line.

### `components/DBCluster.jsx`
The sharding widget. Renders 3 shard cards, each with one PRIMARY card (blue) + 2 REPLICA cards (white). Pulses any node receiving an op, bumps r/w counters locally between REST polls, and prints recent ops to a live log strip.

### `components/Layout.jsx`
Sidebar nav (Architecture / Banking / Sys Health / Concepts / Code Walkthrough), email + role pill, logout button.

### `components/ProtectedRoute.jsx`
Redirects to `/login` if not authed; to `/dashboard` if not admin (when `adminOnly` set).

### `pages/Login.jsx` / `Register.jsx`
Demo credentials are pre-filled on Login so you can hit "Sign in" immediately.

### `pages/Dashboard.jsx`
The hero page. Renders the architecture canvas, last-trace inspector, service health panel, global metrics card, **DB cluster widget**.

### `pages/Banking.jsx`
"Open account" + "Transfer (saga)" forms. Each action plays its trace on the animated canvas above the forms. Below are two tables: accounts (with balances) and transaction history.

### `pages/SystemHealth.jsx`
Devtools-style page: service health, live event-log, cache stats, notifications outbox, fraud flagged list.

### `pages/Concepts.jsx`
12 concept cards. Each cites the exact source file so you can read the implementation.

### `pages/CodeWalkthrough.jsx`
The same map you're reading now, in-app, plus an ASCII class diagram.

---

## 8. Tests (`backend/tests/`)

- `test_architect_bank.py` — 22 tests covering auth, accounts CRUD, the SAGA, ledger double-entry, system observability, RBAC + service toggle, fraud detection.
- `test_ws_and_db_cluster.py` — 8 tests covering the WebSocket channel and the sharded routing (writes → primary, reads → replica, md5-determinism).

Run them with `pytest -q` from `backend/`.

---

## Reading-order checklist

1. `backend/core/interfaces.py`
2. `backend/core/event_bus.py`
3. `backend/core/security.py`
4. `backend/repositories/account_repo.py`
5. `backend/services/accounts_service.py`
6. **`backend/services/transactions_service.py`** ← the SAGA
7. `backend/gateway/api_gateway.py`
8. `backend/server.py`
9. `frontend/src/components/ArchitectureCanvas.jsx`
10. `frontend/src/components/DBCluster.jsx`

After those 10 files you've seen every important pattern in the codebase.
