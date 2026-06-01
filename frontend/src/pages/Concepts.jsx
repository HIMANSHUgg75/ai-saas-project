import React from "react";
import Layout from "@/components/Layout";

const concepts = [
  {
    name: "API Gateway",
    where: "backend/gateway/api_gateway.py",
    blurb: "Single entry point. Handles routing, auth, rate-limiting, telemetry. Hides the topology behind it from clients.",
  },
  {
    name: "Repository Pattern",
    where: "backend/repositories/*.py",
    blurb: "Each `Mongo*Repository` implements `IRepository`. Business code depends on the interface, not on Mongo. Swap to Postgres or in-memory without touching services.",
  },
  {
    name: "Dependency Inversion / Abstraction",
    where: "backend/core/interfaces.py",
    blurb: "All interfaces (IRepository, ICache, IEventBus, BaseService) live here. High-level modules depend on these abstractions.",
  },
  {
    name: "Event-Driven Architecture",
    where: "backend/core/event_bus.py",
    blurb: "Producers (TransactionsService) publish events; consumers (FraudService, NotificationsService) subscribe. Decouples slow async work from the synchronous request path.",
  },
  {
    name: "Saga / Compensating Action",
    where: "backend/services/transactions_service.py :: transfer()",
    blurb: "Money transfer is a multi-step saga: debit → credit → ledger → publish. If credit fails we COMPENSATE by refunding the debit — the distributed-tx alternative to 2PC.",
  },
  {
    name: "Cache-aside",
    where: "backend/services/accounts_service.py :: list_for_user()",
    blurb: "Service checks cache first, falls back to DB, then warms the cache. Invalidates on writes. Hit/miss ratio is on the dashboard.",
  },
  {
    name: "Circuit Breaker",
    where: "backend/core/circuit_breaker.py",
    blurb: "3-state machine: CLOSED → OPEN (fail fast after N failures) → HALF_OPEN (probe). Visible per-service on the health panel.",
  },
  {
    name: "Service Registry",
    where: "backend/core/service_registry.py",
    blurb: "Tracks each microservice's UP / DEGRADED / DOWN status. Admin can flip a service down to demo graceful degradation.",
  },
  {
    name: "Telemetry / Distributed Trace",
    where: "backend/core/telemetry.py + core/trace.py",
    blurb: "Per-request spans are returned to the frontend so the diagram can animate the exact path the request took.",
  },
  {
    name: "JWT + bcrypt Auth",
    where: "backend/core/security.py",
    blurb: "httpOnly access + refresh cookies. Bcrypt-hashed passwords. Role-based deps (`require_admin`).",
  },
  {
    name: "Append-only Ledger",
    where: "backend/services/ledger_service.py",
    blurb: "Every transfer writes one DEBIT + one CREDIT row. update/delete are forbidden — the auditability backbone of banking systems.",
  },
  {
    name: "Idempotent Admin Seeding",
    where: "backend/services/auth_service.py :: seed_admin()",
    blurb: "Runs on every startup; only creates the admin if missing, rotates the hash if the .env password changed.",
  },
];

export default function Concepts() {
  return (
    <Layout>
      <div className="p-6 max-w-[1600px] mx-auto">
        <h1 className="text-2xl font-bold tracking-tight">Concepts Library</h1>
        <p className="text-xs font-mono text-gray-500 mt-1 mb-5">
          Twelve system-design patterns implemented in this codebase. Each card cites the exact file.
        </p>

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {concepts.map((c) => (
            <div key={c.name} className="border-2 border-black bg-white"
              data-testid={`concept-${c.name.replace(/[^a-z0-9]+/gi, "-").toLowerCase()}`}>
              <div className="border-b-2 border-black px-3 py-2 bg-gray-50">
                <div className="text-sm font-bold tracking-tight">{c.name}</div>
                <div className="text-[10px] font-mono text-gray-500 mt-0.5">{c.where}</div>
              </div>
              <div className="p-3 text-xs leading-relaxed text-gray-700">{c.blurb}</div>
            </div>
          ))}
        </div>
      </div>
    </Layout>
  );
}
