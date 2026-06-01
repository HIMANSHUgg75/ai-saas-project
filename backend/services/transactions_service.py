"""
services/transactions_service.py
================================
Money transfer with the classical SAGA pattern:

   1. Debit source account
   2. Credit destination account
   3. Append ledger entry
   4. Publish TransactionCreated event
       -> consumed asynchronously by FraudService + NotificationsService

If step 2 fails we COMPENSATE step 1 by refunding the source.

This is the canonical illustration of a distributed transaction without
two-phase commit.
"""
from __future__ import annotations

from fastapi import HTTPException

from core.event_bus import event_bus
from core.interfaces import BaseService
from core.trace import Trace
from repositories.transaction_repo import MongoTransactionRepository
from services.accounts_service import AccountsService
from services.ledger_service import LedgerService


class TransactionsService(BaseService):
    name = "transactions"

    def __init__(
        self,
        repo: MongoTransactionRepository,
        accounts: AccountsService,
        ledger: LedgerService,
    ) -> None:
        super().__init__()
        self.repo = repo
        self.accounts = accounts
        self.ledger = ledger

    async def health(self) -> dict:
        return {"service": self.name, "ok": True}

    # ------------------------------------------------------------------ saga
    async def transfer(
        self, from_account: str, to_account: str, amount: float, trace: Trace
    ) -> dict:
        if amount <= 0:
            raise HTTPException(status_code=400, detail="Amount must be positive")
        if from_account == to_account:
            raise HTTPException(status_code=400, detail="From and To accounts cannot be the same")

        # ------------ load accounts
        sp = trace.span("db", "load accounts")
        src = await self.accounts.get(from_account)
        dst = await self.accounts.get(to_account)
        sp.finish()
        if not src or not dst:
            raise HTTPException(status_code=404, detail="Account(s) not found")
        if src["balance"] < amount:
            raise HTTPException(status_code=400, detail="Insufficient funds")

        # ------------ SAGA step 1: debit source
        sp = trace.span("accounts", "debit source (saga step 1)")
        await self.accounts.adjust(from_account, -amount)
        sp.finish()

        # ------------ SAGA step 2: credit destination
        try:
            sp = trace.span("accounts", "credit destination (saga step 2)")
            await self.accounts.adjust(to_account, +amount)
            sp.finish()
        except Exception as exc:  # noqa: BLE001
            # ---------- compensating action
            sp = trace.span("accounts", "COMPENSATE: refund source")
            await self.accounts.adjust(from_account, +amount)
            sp.finish("compensated", note=str(exc))
            raise HTTPException(status_code=500, detail="Transfer failed; refunded") from exc

        # ------------ persist tx
        sp = trace.span("db", "insert transaction")
        tx = await self.repo.create({
            "from_account": from_account,
            "to_account": to_account,
            "amount": float(amount),
            "currency": "USD",
            "status": "completed",
        })
        sp.finish()

        # ------------ append ledger (double-entry)
        sp = trace.span("ledger", "append entries")
        await self.ledger.record_transfer(tx)
        sp.finish()

        # ------------ publish event (fans out to fraud + notifications)
        sp = trace.span("queue", "publish TransactionCreated")
        await event_bus.publish("TransactionCreated", {
            "transaction_id": tx["id"],
            "from": from_account,
            "to": to_account,
            "amount": amount,
        })
        sp.finish()

        return tx

    async def history(self, account_id: str | None = None) -> list[dict]:
        if account_id:
            return await self.repo.list_for_account(account_id)
        return await self.repo.list()
    
# https://claude.ai/chat/2e383047-6563-4060-87bd-38fae00dd6da
# https://chat.deepseek.com/a/chat/s/ab6a1e04-4bb6-409d-a4ef-2df7392f9c8f
# https://chatgpt.com/c/6a0f4e19-5adc-83e8-b80d-c6d302aea608


# One noisy tenant can't ruin everyone else. who is a noisy tenant in a real company
# In a real company (especially in cloud / SaaS / multi‑tenant systems), a “noisy tenant” is one customer (or account) whose behavior consumes a disproportionate share of shared resources, and can degrade performance for all the other tenants if not controlled.

# Who is a “noisy tenant” in a company?

# Examples in a real‑world SaaS / cloud setup:

# A single customer who:

# Runs thousands of concurrent API calls per second while others average a few per second.

# Uploads huge files or streams massive data to your shared storage or analytics pipeline.

# Spawns many background jobs (e.g., exports, reports, ML jobs) that overload the shared queue or database.

# Without proper limits (rate‑limiting, quotas, isolation), that customer becomes the “noisy tenant” whose load spills over to other customers, causing:

# Slower API responses for everyone.

# Higher latency in queues or DB queries.

# Occasional timeouts or errors for well‑behaved tenants.

# Analogy from real life

# Think of a shared gym:

# Most members use equipment politely and rotate quickly → everyone gets a good experience.

# One member holds the treadmill for 3 hours non‑stop, or plays music very loud → they become the “noisy tenant” of the gym.

# The gym owner then steps in (enforces time limits, re‑schedules) so one loud / greedy user doesn’t ruin the experience for everyone else.

# In a company, the same idea applies: rate‑limiting, quotas, and resource isolation ensure one noisy tenant cannot ruin performance for the rest.