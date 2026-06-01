# Architect Bank — System Design Learning Platform

## Original problem statement
> "Guide me build a system that would help me understand systems in a better way... a system that
> could easily handle huge number of skeletons... an actual company project... animation
> diagrams... microservices, abstractions, interface, OOP concepts. Domain = Banking. Show every
> Core Mastery Area of a Software Architect."

## User choices
- Domain: **Banking** (Accounts, Transactions, Ledger, Fraud, Notifications)
- Microservices: **Simulated inside one FastAPI app** with clear module boundaries + abstractions
- Animated diagrams: **Request flow → API Gateway → Services → DB → Cache → Queue (animated packets)**
- LLM tutor: **No**
- Auth: **JWT (admin + user)**

## Architecture implemented
```
core/
  interfaces.py        IRepository[T], ICache, IEventBus, BaseService   (Dependency Inversion)
  event_bus.py         InMemoryEventBus  (pub/sub, ring-buffer history)
  cache.py             InMemoryCache     (TTL + hit/miss telemetry)
  circuit_breaker.py   3-state CB + BreakerRegistry
  service_registry.py  UP / DEGRADED / DOWN
  telemetry.py         per-service req/err/latency counters
  trace.py             Trace + Span (distributed-trace returned to FE)
  security.py          bcrypt + JWT + FastAPI deps (get_current_user, require_admin)
repositories/  Mongo*Repository  (implements IRepository)
services/      AuthService, AccountsService, TransactionsService (SAGA),
               LedgerService, FraudService, NotificationsService
gateway/       api_gateway.py  (only place that talks to FastAPI; routes wrap
               every service call with CB + telemetry + service-registry checks)
server.py      app entrypoint: env + Mongo + ServiceGraph + indexes + admin seed
```

## Patterns demonstrated (cited in /concepts page)
API Gateway · Repository pattern · Dependency Inversion · Event-Driven (pub/sub) ·
SAGA + Compensating Action · Cache-aside · Circuit Breaker · Service Registry ·
Distributed Trace · JWT+bcrypt Auth · Append-only Ledger · Idempotent Admin Seeding.

## Frontend (React + Tailwind, brutalist/Grafana aesthetic)
- /login, /register
- /dashboard       — live animated SVG topology + service health + global metrics + last-trace
- /banking         — accounts + transfer (saga) forms + history tables; actions animate the diagram
- /system          — service health, event-bus log, cache stats, notifications, fraud
- /concepts        — 12 concept cards each citing the exact source file
- /walkthrough     — file-by-file map + ASCII class diagram

## Implemented (2026-02-18)
- Backend: all 16 documented patterns, 17 endpoints, 4 Mongo collections, idempotent admin+user seed
- Frontend: 5 pages, animated topology, role-based UI (admin can toggle services DOWN), trace visualization
- Tests: 22/22 pytest backend tests passing (see /app/backend/tests/test_architect_bank.py)

## Added (2026-02-19) — Live streaming + sharding visualization
- **WebSocket push** (`/api/ws/stream`) — single channel emits `{type:'event'|'trace'|'db'|'snapshot'}` messages.
  - Replaces the 2-second HTTP polling on /system page for events.
  - Every completed request broadcasts its distributed trace → diagram animates without re-querying.
  - Reconnect with exponential backoff on the FE.
- **MongoDB cluster sim** (`core/db_cluster.py`) — 3 shards × (1 primary + 2 replicas).
  - `md5(shard_key) % 3` routing, writes → primary, reads → replicas round-robin.
  - Every repository call records the routed op and pulses the corresponding node on the new `DBCluster` widget.
  - Live op log (live shard ops with WRITE/READ + collection + shard + node + key).
- Tests: 30/30 (added /app/backend/tests/test_ws_and_db_cluster.py — 8 tests)

## Backlog (P1)
- Distributed-trace export to OTLP / Jaeger
- WebSocket push of events (currently 2s polling)
- "Demo mode" toggle on Concepts page that auto-runs canned scenarios
- Add database sharding visualization
- Add rate-limit & DDoS-protection middleware demo

## Backlog (P2)
- Hook a real Redis container + real Kafka (would require multi-process)
- Add gRPC alongside REST for one service to demonstrate the protocol
- Persistent ledger export to CSV
