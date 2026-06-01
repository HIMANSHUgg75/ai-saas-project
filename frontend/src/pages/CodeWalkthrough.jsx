import React from "react";
import Layout from "@/components/Layout";

const tree = [
  {
    title: "backend/core/  — cross-cutting abstractions",
    items: [
      { name: "interfaces.py",       desc: "ABCs: IRepository[T], ICache, IEventBus, BaseService. Dependency Inversion entrypoint." },
      { name: "event_bus.py",        desc: "InMemoryEventBus(IEventBus). Pub/sub, ring-buffer history." },
      { name: "cache.py",            desc: "InMemoryCache(ICache). TTL + hit/miss telemetry." },
      { name: "circuit_breaker.py",  desc: "CircuitBreaker (state machine) + BreakerRegistry." },
      { name: "service_registry.py", desc: "ServiceRegistry — UP / DEGRADED / DOWN." },
      { name: "telemetry.py",        desc: "Per-service req/err/latency counters." },
      { name: "trace.py",            desc: "Trace + Span — the distributed-trace returned with every response." },
      { name: "security.py",         desc: "bcrypt, JWT, FastAPI deps (get_current_user, require_admin)." },
    ],
  },
  {
    title: "backend/repositories/  — concretions",
    items: [
      { name: "user_repo.py",        desc: "MongoUserRepository(IRepository[dict])" },
      { name: "account_repo.py",     desc: "MongoAccountRepository — also exposes adjust_balance()." },
      { name: "transaction_repo.py", desc: "MongoTransactionRepository — indexed on from/to." },
      { name: "ledger_repo.py",      desc: "MongoLedgerRepository — append-only (update/delete raise)." },
    ],
  },
  {
    title: "backend/services/  — microservices",
    items: [
      { name: "auth_service.py",          desc: "AuthService(BaseService). register / login / logout / seed_admin." },
      { name: "accounts_service.py",      desc: "AccountsService — cache-aside list, open_account publishes AccountOpened." },
      { name: "transactions_service.py",  desc: "TransactionsService — transfer() is the SAGA with compensating action." },
      { name: "ledger_service.py",        desc: "LedgerService — double-entry ledger writer." },
      { name: "fraud_service.py",         desc: "FraudService — subscribes to TransactionCreated, emits FraudFlagged." },
      { name: "notifications_service.py", desc: "NotificationsService — subscribes to many topics." },
    ],
  },
  {
    title: "backend/gateway/  — public API surface",
    items: [
      { name: "api_gateway.py", desc: "Single FastAPI router. Wraps every service call with telemetry + circuit-breaker + service-registry. Returns trace alongside data." },
    ],
  },
];

export default function CodeWalkthrough() {
  return (
    <Layout>
      <div className="p-6 max-w-[1600px] mx-auto">
        <h1 className="text-2xl font-bold tracking-tight">Code Walkthrough</h1>
        <p className="text-xs font-mono text-gray-500 mt-1 mb-5">
          The codebase is intentionally split by concern. Read in this order — top to bottom — and the OOP layering becomes obvious.
        </p>

        <div className="space-y-5">
          {tree.map((section) => (
            <div key={section.title} className="border-2 border-black bg-white">
              <div className="border-b-2 border-black px-3 py-2 bg-gray-50 text-xs font-bold uppercase tracking-widest">
                {section.title}
              </div>
              <table className="w-full text-left text-xs font-mono">
                <tbody>
                  {section.items.map((it) => (
                    <tr key={it.name} className="border-b border-gray-200">
                      <td className="px-3 py-2 align-top text-blue-700 whitespace-nowrap">{it.name}</td>
                      <td className="px-3 py-2 align-top text-gray-700">{it.desc}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}

          <div className="border-2 border-black bg-white p-4">
            <div className="text-xs font-bold uppercase tracking-widest mb-2">Class diagram (text view)</div>
            <pre className="text-[11px] font-mono leading-relaxed bg-gray-50 border border-gray-300 p-3 overflow-auto">{`
   IRepository[T] ◀──── MongoUserRepository
                  ◀──── MongoAccountRepository
                  ◀──── MongoTransactionRepository
                  ◀──── MongoLedgerRepository

   BaseService ◀── AuthService          (uses MongoUserRepository)
              ◀── AccountsService      (uses MongoAccountRepository + ICache)
              ◀── TransactionsService  (uses AccountsService, LedgerService, IEventBus)   ★ SAGA
              ◀── LedgerService        (uses MongoLedgerRepository)
              ◀── FraudService         (subscribes IEventBus)
              ◀── NotificationsService (subscribes IEventBus)

   ServiceGraph  ──▶ owns every service+repo singleton (composition root)
   APIGateway    ──▶ HTTP routes → ServiceGraph.<service>
                  + CircuitBreaker, Telemetry, ServiceRegistry checks
`}</pre>
          </div>
        </div>
      </div>
    </Layout>
  );
}
