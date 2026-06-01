# Architect Bank — System Design Learning Platform

A working, runnable codebase that demonstrates the **core mastery areas of a software architect** in a single banking app:
scalable architecture, microservices (simulated), abstractions/interfaces, OOP, distributed systems patterns,
event-driven architecture, caching, sharding, circuit-breaker, JWT auth, observability, and live animated diagrams.

> **Domain**: Banking  •  **Stack**: FastAPI · MongoDB · React · TailwindCSS · WebSockets

---

## Quick start (local — VS Code)

### Prerequisites
- Python 3.11+
- Node 18+, Yarn
- MongoDB running locally on `mongodb://localhost:27017`

### 1. Backend
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# optional: override the seeded admin
cp .env.example .env  2>/dev/null || true
uvicorn server:app --reload --host 0.0.0.0 --port 8001
```
The API will be live at <http://localhost:8001/api>. On startup the admin and a demo user are seeded:
```
admin@bank.io / admin123    (role=admin)
user@bank.io  / user123     (role=user)
```

### 2. Frontend
```bash
cd frontend
yarn install
# set REACT_APP_BACKEND_URL in .env to http://localhost:8001  (for local dev)
yarn start
```
Open <http://localhost:3000>.

---

## What's inside

| Layer | Folder | Purpose |
|---|---|---|
| Abstractions | `backend/core/interfaces.py` | `IRepository[T]`, `ICache`, `IEventBus`, `BaseService` — the Dependency-Inversion contract every service depends on. |
| Cross-cutting | `backend/core/{event_bus,cache,circuit_breaker,service_registry,telemetry,trace,security,ws_manager,db_cluster}.py` | Building blocks (pub/sub bus, cache with hit/miss stats, 3-state CB, JWT helpers, simulated 3-shard cluster, WS broadcaster). |
| Repositories | `backend/repositories/*.py` | Concrete Mongo implementations of `IRepository`. Each call records a routed shard-op. |
| Services | `backend/services/*.py` | The 6 simulated microservices — Auth, Accounts, Transactions (SAGA), Ledger, Fraud, Notifications. |
| Gateway | `backend/gateway/api_gateway.py` | The only file that talks to FastAPI. Wraps every call with telemetry + circuit-breaker + service-registry + distributed-trace + WS broadcast. |
| Frontend | `frontend/src/{pages,components,context,lib}` | React UI: animated SVG topology, live service-health panel, banking ops terminal, WS-driven event log, DB cluster widget, concept cards, code walkthrough. |

See [`ARCHITECTURE.md`](./ARCHITECTURE.md) for a paragraph-per-file deep dive.

---

## Patterns demonstrated (each cited to a file in the `/concepts` UI page)

1. **API Gateway** — `backend/gateway/api_gateway.py`
2. **Repository Pattern** — `backend/repositories/*.py`
3. **Dependency Inversion / Abstraction** — `backend/core/interfaces.py`
4. **Event-Driven Architecture** (pub/sub) — `backend/core/event_bus.py`
5. **SAGA + Compensating Action** — `backend/services/transactions_service.py :: transfer()`
6. **Cache-aside** — `backend/services/accounts_service.py :: list_for_user()`
7. **Circuit Breaker** (closed → open → half-open) — `backend/core/circuit_breaker.py`
8. **Service Registry** — `backend/core/service_registry.py`
9. **Telemetry / Distributed Trace** — `backend/core/{telemetry,trace}.py`
10. **JWT + bcrypt Auth** — `backend/core/security.py`
11. **Append-only Ledger** (double-entry) — `backend/services/ledger_service.py`
12. **Idempotent Admin Seeding** — `backend/services/auth_service.py :: seed_admin()`
13. **WebSocket fan-out** — `backend/core/ws_manager.py`
14. **Sharded MongoDB cluster sim** (3 shards × 1 primary + 2 replicas; `md5(key) % 3`) — `backend/core/db_cluster.py`

---

## UI pages

- `/login`, `/register` — JWT auth (httpOnly cookies)
- `/dashboard` — live animated topology + service health + global metrics + **DB cluster widget**
- `/banking` — open account, transfer (SAGA), accounts + transaction tables
- `/system` — service health + WS event log + cache stats + notifications + fraud
- `/concepts` — 12 concept cards each citing a source file
- `/walkthrough` — file-by-file map + ASCII class diagram

---

## Tests

```bash
cd backend
pytest -q
```
30/30 passing — see `backend/tests/test_architect_bank.py` and `backend/tests/test_ws_and_db_cluster.py`.

---

## File tree (high level)

```
.
├── backend/
│   ├── server.py
│   ├── requirements.txt
│   ├── core/         (10 files — abstractions + cross-cutting)
│   ├── repositories/ (4 files — Mongo impls)
│   ├── services/     (6 microservices)
│   ├── gateway/      (api_gateway.py)
│   └── tests/        (pytest suite — 30 tests)
└── frontend/
    ├── package.json
    └── src/
        ├── App.js + index.js + index.css
        ├── lib/      (api.js, ws.js)
        ├── context/  (AuthContext, TraceContext)
        ├── components/ (Layout, ArchitectureCanvas, ServiceHealthPanel,
        │                EventLog, DBCluster, ProtectedRoute)
        └── pages/    (Login, Register, Dashboard, Banking, SystemHealth,
                       Concepts, CodeWalkthrough)
```
