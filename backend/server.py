"""
server.py
=========
FastAPI application entry-point.

This file does NOT contain business logic. It only:
  1. Loads env vars (must happen before any other import that reads env).
  2. Creates the Mongo client + database.
  3. Builds the singleton ServiceGraph (auth, accounts, transactions,
     ledger, fraud, notifications + repositories).
  4. Mounts the API-Gateway router under `/api`.
  5. Registers startup hooks (admin seeding, Mongo indexes).
"""
from dotenv import load_dotenv
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).parent
sys.path.insert(0, str(ROOT_DIR))
load_dotenv(ROOT_DIR / ".env")

# all other imports below this line ------------------------------------
import logging
import os

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from motor.motor_asyncio import AsyncIOMotorClient
from starlette.middleware.cors import CORSMiddleware


# ----- logging --------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("server")


# ----- Mongo ----------------------------------------------------------
mongo_url = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
db_name = os.environ.get("DB_NAME", "architect_bank")
if "MONGO_URL" not in os.environ:
    logger.warning("MONGO_URL not set; defaulting to %s", mongo_url)
if "DB_NAME" not in os.environ:
    logger.warning("DB_NAME not set; defaulting to %s", db_name)
client = AsyncIOMotorClient(mongo_url)
db = client[db_name]


# ----- App ------------------------------------------------------------
app = FastAPI(title="Architect Bank — Microservices Learning Platform")

# Build the service graph (must happen AFTER `db` exists so we can wire
# concrete Mongo repositories into each service).
from gateway.api_gateway import ServiceGraph, build_router  # noqa: E402

graph = ServiceGraph(db)
app.include_router(build_router(graph))


# ----- WebSocket stream ----------------------------------------------
# A single channel that pushes:
#   {"type": "event", "data": {...}}   event-bus topics
#   {"type": "trace", "trace": {...}}  completed request traces
#   {"type": "db",    "data": {...}}   simulated shard ops
from core.ws_manager import ws_manager  # noqa: E402


@app.websocket("/api/ws/stream")
async def ws_stream(ws: WebSocket) -> None:
    await ws_manager.connect(ws)
    try:
        # Greet the new client with a snapshot so the dashboard has
        # immediate state even before anything happens.
        from core.event_bus import event_bus  # noqa: WPS433
        await ws.send_json({"type": "snapshot", "events": event_bus.recent(20)})
        while True:
            # We don't expect any inbound traffic, but receive_text() keeps
            # the connection alive and detects disconnect.
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001
        pass
    finally:
        await ws_manager.disconnect(ws)


# ----- CORS -----------------------------------------------------------
# In production we use the explicit FRONTEND_URL. CORS_ORIGINS may still
# be set to "*" for local development.
cors_origins_env = os.environ.get("CORS_ORIGINS", "*")
# If CORS_ORIGINS is "*" we enable a safe set of localhost origins and
# allow credentials for local development so HttpOnly cookies work in the
# browser during dev. In production set CORS_ORIGINS explicitly.
if cors_origins_env.strip() == "*":
    allow_origins = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:3002",
        "http://localhost:8000",
        "http://localhost:8001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:8001",
    ]
    allow_credentials = True
    logger.warning("CORS_ORIGINS='*' detected — enabling localhost origins and credentials for dev")
else:
    allow_origins = [o.strip() for o in cors_origins_env.split(",") if o.strip()]
    allow_credentials = True

frontend_url = os.environ.get("FRONTEND_URL")
if frontend_url and frontend_url not in allow_origins:
    allow_origins.append(frontend_url)
    allow_credentials = True

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ----- startup --------------------------------------------------------
@app.on_event("startup")
async def on_startup() -> None:
    # Indexes
    await db.users.create_index("email", unique=True)
    await db.accounts.create_index("id", unique=True)
    await db.accounts.create_index("owner_id")
    await db.transactions.create_index("id", unique=True)
    await db.transactions.create_index([("from_account", 1)])
    await db.transactions.create_index([("to_account", 1)])
    await db.ledger.create_index("id", unique=True)
    await db.ledger.create_index([("account_id", 1)])

    # Seed admin + demo user
    await graph.auth.seed_admin()

    logger.info("Architect Bank gateway READY — services=%s",
                ",".join(s["service"] for s in __import__("core.service_registry",
                                                          fromlist=["registry"]).registry.all()))


@app.on_event("shutdown")
async def shutdown_db_client() -> None:
    client.close()


# fan out -> one signal many reaction 
