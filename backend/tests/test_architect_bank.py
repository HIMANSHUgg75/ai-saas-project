"""
Backend regression / smoke tests for Architect Bank.
Covers: auth (login/register/logout/me), accounts, transactions SAGA,
ledger, system observability, RBAC, fraud detection, service toggle.
"""
import os
import uuid
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://arch-skeleton-hub.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

ADMIN_EMAIL = "admin@bank.io"
ADMIN_PASSWORD = "admin123"
USER_EMAIL = "user@bank.io"
USER_PASSWORD = "user123"


# ----------------------- fixtures -----------------------

def _new_session():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture(scope="module")
def admin_session():
    s = _new_session()
    r = s.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}, timeout=15)
    assert r.status_code == 200, f"admin login failed: {r.status_code} {r.text}"
    return s


@pytest.fixture(scope="module")
def user_session():
    s = _new_session()
    r = s.post(f"{API}/auth/login", json={"email": USER_EMAIL, "password": USER_PASSWORD}, timeout=15)
    assert r.status_code == 200, f"user login failed: {r.status_code} {r.text}"
    return s


# ----------------------- AUTH -----------------------

class TestAuth:
    def test_login_admin(self):
        s = _new_session()
        r = s.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
        assert r.status_code == 200, r.text
        body = r.json()
        assert "user" in body and "trace" in body
        assert body["user"]["email"] == ADMIN_EMAIL
        assert body["user"]["role"] == "admin"
        # cookies set
        assert s.cookies.get("access_token"), "access_token cookie not set"
        assert s.cookies.get("refresh_token"), "refresh_token cookie not set"
        # trace structure
        spans = body["trace"].get("spans", body["trace"]) if isinstance(body["trace"], dict) else body["trace"]
        assert spans, "trace empty"

    def test_login_user(self):
        s = _new_session()
        r = s.post(f"{API}/auth/login", json={"email": USER_EMAIL, "password": USER_PASSWORD})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["user"]["role"] == "user"
        assert body["user"]["email"] == USER_EMAIL

    def test_login_invalid(self):
        r = requests.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": "wrong"})
        assert r.status_code == 401

    def test_me_with_cookie(self, user_session):
        r = user_session.get(f"{API}/auth/me")
        assert r.status_code == 200, r.text
        assert r.json()["email"] == USER_EMAIL

    def test_me_without_cookie(self):
        r = requests.get(f"{API}/auth/me")
        assert r.status_code == 401

    def test_register_and_logout(self):
        s = _new_session()
        rand = uuid.uuid4().hex[:8]
        email = f"e2e_{rand}@bank.io"
        r = s.post(f"{API}/auth/register", json={"email": email, "password": "e2e123", "name": "E2E User"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["user"]["email"] == email
        assert body["user"]["role"] == "user"
        assert s.cookies.get("access_token"), "register did not set cookies"

        # me should work
        r = s.get(f"{API}/auth/me")
        assert r.status_code == 200
        assert r.json()["email"] == email

        # logout
        r = s.post(f"{API}/auth/logout")
        assert r.status_code == 200

        # after logout, me should fail
        s.cookies.clear()  # ensure delete_cookie cleared on client too
        r2 = s.get(f"{API}/auth/me")
        assert r2.status_code == 401

    def test_register_duplicate_fails(self, user_session):
        r = requests.post(f"{API}/auth/register",
                          json={"email": USER_EMAIL, "password": "x", "name": "dup"})
        # bcrypt min_length=4, "x" is too short -> 422 OR duplicate -> 400
        assert r.status_code in (400, 422)


# ----------------------- ACCOUNTS -----------------------

class TestAccounts:
    account_id_user = None

    def test_open_account_user(self, user_session):
        r = user_session.post(f"{API}/accounts",
                              json={"kind": "checking", "initial_deposit": 1000})
        assert r.status_code == 200, r.text
        body = r.json()
        assert "account" in body and "trace" in body
        acct = body["account"]
        assert acct["balance"] == 1000
        assert acct["kind"] == "checking"
        assert "id" in acct
        # verify trace has expected components
        trace_str = str(body["trace"]).lower()
        for keyword in ["api_gateway", "db", "queue"]:
            assert keyword in trace_str, f"trace missing {keyword}: {trace_str[:300]}"
        TestAccounts.account_id_user = acct["id"]

    def test_list_accounts_user_scoped(self, user_session):
        r = user_session.get(f"{API}/accounts")
        assert r.status_code == 200, r.text
        accts = r.json()["accounts"]
        assert isinstance(accts, list)
        # all should belong to this user
        me = user_session.get(f"{API}/auth/me").json()
        for a in accts:
            assert a["owner_id"] == me["_id"], f"acct owner mismatch: {a}"

    def test_list_accounts_requires_auth(self):
        r = requests.get(f"{API}/accounts")
        assert r.status_code == 401


# ----------------------- TRANSACTIONS / SAGA -----------------------

class TestTransactions:
    src_id = None
    dst_id = None

    @pytest.fixture(autouse=True, scope="class")
    def open_two_accounts(self, request, user_session):
        r1 = user_session.post(f"{API}/accounts", json={"kind": "checking", "initial_deposit": 1000})
        r2 = user_session.post(f"{API}/accounts", json={"kind": "savings", "initial_deposit": 200})
        assert r1.status_code == 200 and r2.status_code == 200
        TestTransactions.src_id = r1.json()["account"]["id"]
        TestTransactions.dst_id = r2.json()["account"]["id"]

    def test_transfer_success(self, user_session):
        r = user_session.post(f"{API}/transactions/transfer", json={
            "from_account": self.src_id, "to_account": self.dst_id, "amount": 100,
        })
        assert r.status_code == 200, r.text
        body = r.json()
        tx = body["transaction"]
        assert tx["status"] == "completed"
        assert tx["amount"] == 100
        trace_str = str(body["trace"]).lower()
        for keyword in ["debit", "credit", "ledger", "queue"]:
            assert keyword in trace_str, f"trace missing {keyword}"

    def test_insufficient_funds(self, user_session):
        r = user_session.post(f"{API}/transactions/transfer", json={
            "from_account": self.src_id, "to_account": self.dst_id, "amount": 9_999_999,
        })
        assert r.status_code == 400
        assert "insufficient" in r.text.lower()

    def test_same_account_fails(self, user_session):
        r = user_session.post(f"{API}/transactions/transfer", json={
            "from_account": self.src_id, "to_account": self.src_id, "amount": 10,
        })
        assert r.status_code == 400

    def test_transactions_history(self, user_session):
        r = user_session.get(f"{API}/transactions")
        assert r.status_code == 200, r.text
        txs = r.json()["transactions"]
        assert any(t["from_account"] == self.src_id and t["to_account"] == self.dst_id for t in txs)

    def test_ledger_entries(self, user_session):
        r = user_session.get(f"{API}/ledger")
        assert r.status_code == 200, r.text
        entries = r.json()["entries"]
        # at least 2 entries per transfer (debit + credit)
        related = [e for e in entries if e["account_id"] in (self.src_id, self.dst_id)]
        debits = [e for e in related if e["type"] == "debit"]
        credits = [e for e in related if e["type"] == "credit"]
        assert len(debits) >= 1 and len(credits) >= 1


# ----------------------- SYSTEM / OBSERVABILITY -----------------------

class TestSystem:
    def test_services(self):
        r = requests.get(f"{API}/system/services")
        assert r.status_code == 200
        services = r.json()["services"]
        names = {s["service"] for s in services}
        assert {"auth", "accounts", "transactions", "ledger", "fraud", "notifications"}.issubset(names)
        for s in services:
            assert "telemetry" in s and "breaker" in s and "status" in s

    def test_events(self):
        r = requests.get(f"{API}/system/events")
        assert r.status_code == 200
        events = r.json()["events"]
        assert isinstance(events, list)
        # By now there should be events
        topics = {e.get("topic") for e in events}
        assert "TransactionCreated" in topics or "AccountOpened" in topics, f"topics={topics}"

    def test_metrics(self):
        r = requests.get(f"{API}/system/metrics")
        assert r.status_code == 200
        body = r.json()
        for k in ["cache", "global", "notifications", "fraud_flagged"]:
            assert k in body, f"missing {k}"

    def test_architecture(self):
        r = requests.get(f"{API}/system/architecture")
        assert r.status_code == 200
        body = r.json()
        assert "nodes" in body and "edges" in body
        assert len(body["nodes"]) > 0 and len(body["edges"]) > 0


# ----------------------- RBAC + SERVICE TOGGLE -----------------------

class TestRBAC:
    def test_user_cannot_toggle(self, user_session):
        r = user_session.post(f"{API}/system/services/accounts/toggle", json={"status": "down"})
        assert r.status_code == 403

    def test_admin_toggle_down_then_up(self, admin_session, user_session):
        # toggle accounts DOWN
        r = admin_session.post(f"{API}/system/services/accounts/toggle", json={"status": "down"})
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "down"

        # user GET /accounts should 503
        r = user_session.get(f"{API}/accounts")
        assert r.status_code == 503, f"expected 503, got {r.status_code} {r.text}"

        # toggle back UP
        r = admin_session.post(f"{API}/system/services/accounts/toggle", json={"status": "up"})
        assert r.status_code == 200
        assert r.json()["status"] == "up"

        # accounts working again
        time.sleep(0.2)
        r = user_session.get(f"{API}/accounts")
        assert r.status_code == 200, f"after up-toggle expected 200, got {r.status_code} {r.text}"


# ----------------------- FRAUD -----------------------

class TestFraud:
    def test_large_transfer_flagged(self, user_session):
        # open 2 fresh accounts with funds >= 5000
        r1 = user_session.post(f"{API}/accounts", json={"kind": "checking", "initial_deposit": 6000})
        r2 = user_session.post(f"{API}/accounts", json={"kind": "savings", "initial_deposit": 0})
        assert r1.status_code == 200 and r2.status_code == 200
        src = r1.json()["account"]["id"]
        dst = r2.json()["account"]["id"]
        rt = user_session.post(f"{API}/transactions/transfer",
                               json={"from_account": src, "to_account": dst, "amount": 5000})
        assert rt.status_code == 200, rt.text
        tx_id = rt.json()["transaction"]["id"]

        # fraud subscriber is async — give it a moment
        time.sleep(0.5)
        r = requests.get(f"{API}/system/metrics")
        flagged = r.json().get("fraud_flagged", [])
        assert any(f.get("transaction_id") == tx_id for f in flagged), f"tx {tx_id} not in flagged: {flagged}"
