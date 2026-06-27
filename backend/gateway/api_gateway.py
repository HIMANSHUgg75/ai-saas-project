"""
gateway/api_gateway.py
======================
The simulated API Gateway. Every public endpoint lives here. The gateway
is responsible for:

  * Routing (URL -> service method)
  * Auth / role checks (delegates to core.security)
  * Cross-cutting concerns:
      - Circuit-breaker per downstream service
      - Telemetry (request counts, latency)
      - Distributed-trace assembly (the response carries a `trace` object
        so the frontend can animate packet flow exactly)

This file is intentionally the only place that talks to FastAPI — every
business module is framework-agnostic.
"""
from __future__ import annotations

import asyncio
import time
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field

from core.circuit_breaker import breakers
from core.event_bus import event_bus
from core.cache import cache
from core.db_cluster import db_cluster
from core.security import get_current_user, require_admin
from core.service_registry import ServiceStatus, registry
from core.telemetry import telemetry
from core.trace import Trace
from core.ws_manager import ws_manager

from services.accounts_service import AccountsService
from services.auth_service import AuthService
from services.fraud_service import FraudService
from services.ledger_service import LedgerService
from services.notifications_service import NotificationsService
from services.transactions_service import TransactionsService


# ---------------------------------------------------------------------------
# Wire factory — bootstraps the singleton service graph.
# ---------------------------------------------------------------------------
class ServiceGraph:
    def __init__(self, db) -> None:
        from repositories.account_repo import MongoAccountRepository
        from repositories.ledger_repo import MongoLedgerRepository
        from repositories.transaction_repo import MongoTransactionRepository
        from repositories.user_repo import MongoUserRepository

        self.users = MongoUserRepository(db)
        self.accounts_repo = MongoAccountRepository(db)
        self.transactions_repo = MongoTransactionRepository(db)
        self.ledger_repo = MongoLedgerRepository(db)

        self.auth = AuthService(self.users)
        self.accounts = AccountsService(self.accounts_repo)
        self.ledger = LedgerService(self.ledger_repo)
        self.transactions = TransactionsService(
            self.transactions_repo, self.accounts, self.ledger
        )
        self.fraud = FraudService()
        self.notifications = NotificationsService()

        for svc in (self.auth, self.accounts, self.transactions, self.ledger, self.fraud, self.notifications):
            registry.register(svc.name)


# ---------------------------------------------------------------------------
# Pydantic request/response schemas
# ---------------------------------------------------------------------------
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4)
    name: str = Field(min_length=1)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class OpenAccountIn(BaseModel):
    kind: str = Field(pattern="^(checking|savings)$")
    initial_deposit: float = Field(ge=0)


class TransferIn(BaseModel):
    from_account: str
    to_account: str
    amount: float = Field(gt=0)


class ToggleServiceIn(BaseModel):
    status: str = Field(pattern="^(up|down|degraded)$")


# ---------------------------------------------------------------------------
# Helper: enforce circuit-breaker + service-registry before calling a service
# ---------------------------------------------------------------------------
def _emit_trace(trace: Trace) -> None:
    """Push the completed trace to every WS subscriber so the diagram
    can animate packets without the FE polling."""
    try:
        ws_manager.fanout({"type": "trace", "trace": trace.to_dict()})
    except Exception:  # noqa: BLE001
        pass


async def _call_service(service_name: str, trace: Trace, coro_factory):
    """Wraps a service call with telemetry + circuit breaker + service-registry."""
    breaker = breakers.get(service_name)
    if service_name != "auth" and not breaker.allow():
        trace.add(service_name, "circuit-breaker", status="rejected",
                  note="OPEN — failing fast")
        telemetry.record(service_name, 0, error=True)
        raise HTTPException(status_code=503, detail=f"{service_name} unavailable (circuit open)")

    if service_name != "auth" and not registry.is_up(service_name):
        breaker.record_failure()
        trace.add(service_name, "registry", status="down", note="service marked DOWN")
        telemetry.record(service_name, 0, error=True)
        raise HTTPException(status_code=503, detail=f"{service_name} is DOWN")

    started = time.time()
    try:
        result = await coro_factory()
        breaker.record_success()
        telemetry.record(service_name, (time.time() - started) * 1000)
        return result
    except HTTPException:
        telemetry.record(service_name, (time.time() - started) * 1000, error=True)
        raise
    except Exception as exc:  # noqa: BLE001
        breaker.record_failure()
        telemetry.record(service_name, (time.time() - started) * 1000, error=True)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Build router
# ---------------------------------------------------------------------------
def build_router(graph: ServiceGraph) -> APIRouter:
    api = APIRouter(prefix="/api")

    # --- root -----------------------------------------------------------
    @api.get("/")
    async def root() -> dict:
        return {
            "message": "Architect Bank API Gateway",
            "services": [s["service"] for s in registry.all()],
        }

    # ====================================================================
    # AUTH
    # ====================================================================
    @api.post("/auth/register")
    async def register(body: RegisterIn, response: Response) -> dict:
        trace = Trace()
        trace.add("api_gateway", "POST /auth/register")
        user = await _call_service("auth", trace, lambda: graph.auth.register(
            body.email, body.password, body.name, response,
        ))
        _emit_trace(trace)
        return {"user": user, "trace": trace.to_dict()}

    @api.post("/auth/login")
    async def login(body: LoginIn, response: Response) -> dict:
        trace = Trace()
        trace.add("api_gateway", "POST /auth/login")
        user = await _call_service("auth", trace, lambda: graph.auth.login(
            body.email, body.password, response,
        ))
        _emit_trace(trace)
        return {"user": user, "trace": trace.to_dict()}

    @api.post("/auth/logout")
    async def logout(response: Response, user=Depends(get_current_user)) -> dict:
        await graph.auth.logout(response)
        return {"ok": True}

    @api.get("/auth/me")
    async def me(user=Depends(get_current_user)) -> dict:
        return user

    # ====================================================================
    # ACCOUNTS
    # ====================================================================
    @api.get("/accounts")
    async def list_accounts(user=Depends(get_current_user)) -> dict:
        trace = Trace()
        trace.add("api_gateway", "GET /accounts")
        scope = {} if user.get("role") == "admin" else {"owner_id": user["_id"]}
        if scope:
            accounts = await _call_service("accounts", trace,
                lambda: graph.accounts.list_for_user(user["_id"], trace))
        else:
            # admin sees everything
            trace.add("db", "find all accounts")
            accounts = await graph.accounts_repo.list()
        _emit_trace(trace)
        return {"accounts": accounts, "trace": trace.to_dict()}

    @api.post("/accounts")
    async def open_account(body: OpenAccountIn, user=Depends(get_current_user)) -> dict:
        trace = Trace()
        trace.add("api_gateway", "POST /accounts")
        account = await _call_service("accounts", trace, lambda: graph.accounts.open_account(
            user["_id"], user["email"], body.kind, body.initial_deposit, trace,
        ))
        _emit_trace(trace)
        return {"account": account, "trace": trace.to_dict()}

    # ====================================================================
    # TRANSACTIONS
    # ====================================================================
    @api.post("/transactions/transfer")
    async def transfer(body: TransferIn, user=Depends(get_current_user)) -> dict:
        trace = Trace()
        trace.add("api_gateway", "POST /transactions/transfer")
        trace.add("auth", "verify JWT")

        # ownership check (admin allowed everywhere)
        if user.get("role") != "admin":
            src = await graph.accounts.get(body.from_account)
            if not src or src.get("owner_id") != user["_id"]:
                raise HTTPException(status_code=403, detail="You do not own this account")

        tx = await _call_service("transactions", trace, lambda: graph.transactions.transfer(
            body.from_account, body.to_account, body.amount, trace,
        ))

        # give async subscribers a moment so the user sees event-bus activity
        await asyncio.sleep(0.05)
        _emit_trace(trace)
        return {"transaction": tx, "trace": trace.to_dict()}

    @api.get("/transactions")
    async def list_transactions(
        account_id: Optional[str] = None, user=Depends(get_current_user),
    ) -> dict:
        trace = Trace()
        trace.add("api_gateway", "GET /transactions")
        items = await _call_service("transactions", trace,
            lambda: graph.transactions.history(account_id))
        _emit_trace(trace)
        return {"transactions": items, "trace": trace.to_dict()}

    # ====================================================================
    # LEDGER
    # ====================================================================
    @api.get("/ledger")
    async def list_ledger(user=Depends(get_current_user)) -> dict:
        trace = Trace()
        trace.add("api_gateway", "GET /ledger")
        items = await _call_service("ledger", trace, lambda: graph.ledger.list())
        _emit_trace(trace)
        return {"entries": items, "trace": trace.to_dict()}

    # ====================================================================
    # SYSTEM / OBSERVABILITY
    # ====================================================================
    @api.get("/system/services")
    async def system_services() -> dict:
        services = []
        for s in registry.all():
            name = s["service"]
            services.append({
                **s,
                "telemetry": telemetry.snapshot(name),
                "breaker": breakers.get(name).snapshot(),
            })
        return {"services": services}

    @api.get("/system/events")
    async def system_events(limit: int = 100) -> dict:
        return {"events": event_bus.recent(limit)}

    @api.get("/system/metrics")
    async def system_metrics() -> dict:
        return {
            "cache": cache.stats(),
            "global": telemetry.global_snapshot(),
            "notifications": graph.notifications.outbox(20),
            "fraud_flagged": graph.fraud.flagged(),
        }

    @api.get("/system/architecture")
    async def system_architecture() -> dict:
        """Static description of the architecture diagram (used by the
        frontend to know which nodes/edges to draw)."""
        return {
            "nodes": [
                {"id": "client",        "label": "Client",        "kind": "external", "x": 10,  "y": 12},
                {"id": "api_gateway",   "label": "API Gateway",   "kind": "gateway",  "x": 50,  "y": 12},
                {"id": "auth",          "label": "Auth",          "kind": "service",  "x": 18,  "y": 35},
                {"id": "accounts",      "label": "Accounts",      "kind": "service",  "x": 35,  "y": 45},
                {"id": "transactions",  "label": "Transactions",  "kind": "service",  "x": 55,  "y": 45},
                {"id": "ledger",        "label": "Ledger",        "kind": "service",  "x": 75,  "y": 45},
                {"id": "fraud",         "label": "Fraud",         "kind": "service",  "x": 55,  "y": 80},
                {"id": "notifications", "label": "Notifications", "kind": "service",  "x": 80,  "y": 80},
                {"id": "cache",         "label": "Redis Cache",   "kind": "infra",    "x": 15,  "y": 65},
                {"id": "db",            "label": "MongoDB",       "kind": "infra",    "x": 35,  "y": 88},
                {"id": "queue",         "label": "Event Bus",     "kind": "infra",    "x": 78,  "y": 28},
            ],
            "edges": [
                ["client", "api_gateway"],
                ["api_gateway", "auth"],
                ["api_gateway", "accounts"],
                ["api_gateway", "transactions"],
                ["api_gateway", "ledger"],
                ["accounts", "cache"],
                ["accounts", "db"],
                ["transactions", "accounts"],
                ["transactions", "ledger"],
                ["ledger", "db"],
                ["transactions", "queue"],
                ["queue", "fraud"],
                ["queue", "notifications"],
            ],
        }

    @api.get("/system/db_cluster")
    async def system_db_cluster() -> dict:
        return db_cluster.snapshot()

    @api.post("/system/services/{service_name}/toggle")
    async def toggle_service(
        service_name: str, body: ToggleServiceIn, _admin=Depends(require_admin),
    ) -> dict:
        try:
            status = ServiceStatus(body.status)
        except ValueError:
            raise HTTPException(status_code=400, detail="invalid status")
        registry.set(service_name, status)
        if status is ServiceStatus.DOWN:
            breakers.get(service_name).force_open()
        else:
            breakers.get(service_name).force_close()
        return {"service": service_name, "status": status.value}

    return api


# dependency -> 

# give an example of dependency in shortt in backend architure
# A simple example of dependency in backend architecture is:

# A UserService class depends on a UserRepository class (or interface) to save or fetch user data from the database.

# In code‑like terms (pseudocode, Java/Python‑style):

# python
# class UserService:
#     def __init__(self, user_repo: UserRepository):
#         self.user_repo = user_repo   # dependency injection

#     def create_user(self, name: str):
#         return self.user_repo.save(name)   # UserService depends on UserRepository
# Here, UserService depends on UserRepository to handle data‑access logic, so the service layer is dependent on the data‑access layer.


# https://claude.ai/chat/2e383047-6563-4060-87bd-38fae00dd6da

