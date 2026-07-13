"""
backend/main.py
================
The bridge, exposed as a FastAPI app.

    Complaint arrives (POST /complaints, or auto-pulled from a CSV)
        -> complaints_queue (status=PENDING)
        -> [worker] llm/smartflow_pipeline.run_pipeline()   -> CLASSIFIED
        -> [worker] keywords/adapter.process_llm_output()   -> COMPLETE

Both background loops (the classify+route worker, and the CSV poller)
start automatically when the app starts (see `lifespan` below) - nothing
extra to run by hand. Robot Framework / queue_poller.py is NOT required
for this bridge; the worker calls the RPA adapter directly in-process.
keywords/queue_poller.py + tests/monitor_and_route.robot are still there
and still work against the same table, in case you want Robot driving
routing for the RPA-tooling side of the assignment instead.

Run locally:
    uvicorn backend.main:app --reload --port 8000   (from project root)

Run in Docker: see Dockerfile / docker-compose.yml.
"""

import json
import logging
import os
import subprocess
import sys
import uuid
from contextlib import asynccontextmanager

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from . import db, worker, csv_poller
from .schemas import ComplaintIn, ComplaintOut

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("smartflow.api")

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WORKER_POLL_INTERVAL = float(os.getenv("WORKER_POLL_INTERVAL", "3"))
WORKER_BATCH_SIZE = int(os.getenv("WORKER_BATCH_SIZE", "5"))
CSV_POLL_INTERVAL = float(os.getenv("CSV_POLL_INTERVAL", "10"))
CSV_POLL_BATCH_SIZE = int(os.getenv("CSV_POLL_BATCH_SIZE", "10"))
CSV_POLL_ENABLED = os.getenv("CSV_POLL_ENABLED", "true").lower() == "true"


def _ensure_db_initialized() -> None:
    """
    Run setup_db.py once at startup so complaints_queue + case tables exist.

    Also: (1) pin BACKEND_DB_PATH to this same file for the whole process,
    so every module that reads it (credit_card_fraud/resources/db_utils.py,
    llm_complaint_loader.py, ...) writes to the SAME database the worker
    uses, even if the operator never exported BACKEND_DB_PATH by hand; and
    (2) create the credit_card_fraud-specific tables (case_events,
    fraud_investigation_cases, notifications_sent) that the automatic
    fraud branch (keywords/credit_card_fraud_branch.py -> credit_card_fraud/
    resources/fraud_investigation_actions.py) depends on - without this,
    every AUTO_PROCESS credit-card-fraud complaint fails at route time with
    "no such table: case_events" the first time the app runs.
    """
    os.makedirs(os.path.dirname(db.DB_PATH), exist_ok=True)
    os.environ.setdefault("BACKEND_DB_PATH", db.DB_PATH)

    subprocess.run([sys.executable, os.path.join(PROJECT_ROOT, "setup_db.py")], check=True)

    sys.path.insert(0, os.path.join(PROJECT_ROOT, "credit_card_fraud", "resources"))
    import db_utils as credit_card_fraud_db  # credit_card_fraud/resources/db_utils.py
    credit_card_fraud_db.setup_database()

    logger.info("Database ready at %s", db.DB_PATH)


@asynccontextmanager
async def lifespan(app: FastAPI):
    _ensure_db_initialized()

    import asyncio
    tasks = [asyncio.create_task(worker.run_forever(WORKER_POLL_INTERVAL, WORKER_BATCH_SIZE))]
    if CSV_POLL_ENABLED:
        tasks.append(asyncio.create_task(csv_poller.run_forever(CSV_POLL_INTERVAL, CSV_POLL_BATCH_SIZE)))
    else:
        logger.info("CSV auto-poll disabled (CSV_POLL_ENABLED=false)")

    yield

    for t in tasks:
        t.cancel()


app = FastAPI(title="SmartFlow LLM->RPA Bridge", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _row_to_out(row: dict) -> ComplaintOut:
    return ComplaintOut(
        complaint_id=row["complaint_id"],
        status=row["status"],
        source=row.get("source", "api"),
        narrative=row.get("narrative"),
        llm_output=json.loads(row["llm_output"]) if row.get("llm_output") else None,
        rpa_result=json.loads(row["rpa_result"]) if row.get("rpa_result") else None,
        error_message=row.get("error_message"),
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
    )


@app.get("/health")
def health():
    import urllib.request

    _ollama_host = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/").removesuffix("/v1")
    ollama_model = os.getenv("OLLAMA_MODEL", "llama3.1")
    ollama_status = "unknown"
    try:
        req = urllib.request.urlopen(f"{_ollama_host}/api/tags", timeout=2)
        data = json.loads(req.read())
        pulled = [m.get("name", "") for m in data.get("models", [])]
        model_ready = any(ollama_model in name for name in pulled)
        ollama_status = "ok" if model_ready else f"running_but_model_not_pulled ({ollama_model})"
    except Exception as exc:
        ollama_status = f"unreachable: {exc}"

    return {"status": "ok", "db_path": db.DB_PATH, "ollama": ollama_status, "model": ollama_model}


@app.post("/complaints", response_model=ComplaintOut, status_code=201)
def submit_complaint(payload: ComplaintIn):
    """
    Push a complaint into the pipeline immediately. Returns the queued
    row with status=PENDING - poll GET /complaints/{id} to see it move
    through CLASSIFIED -> COMPLETE as the background worker picks it up
    (every WORKER_POLL_INTERVAL seconds).
    """
    narrative = payload.narrative or ""
    complaint_id = payload.complaint_id or f"WEB-{uuid.uuid4().hex[:10].upper()}"
    inserted = db.enqueue_complaint(complaint_id, narrative, source="api")
    if not inserted:
        raise HTTPException(status_code=409, detail=f"complaint_id '{complaint_id}' already queued")
    row = db.get_one(complaint_id)
    return _row_to_out(row)


@app.get("/complaints/{complaint_id}", response_model=ComplaintOut)
def get_complaint(complaint_id: str):
    row = db.get_one(complaint_id)
    if row is None:
        raise HTTPException(status_code=404, detail="complaint_id not found")
    return _row_to_out(row)


@app.get("/complaints", response_model=list[ComplaintOut])
def list_recent(limit: int = 20):
    return [_row_to_out(r) for r in db.recent(limit)]


@app.get("/queue/stats")
def stats():
    """Counts per status - PENDING / CLASSIFYING / CLASSIFIED / COMPLETE / FAILED."""
    return db.queue_stats()


@app.post("/queue/run-once")
def run_once():
    """
    Manually trigger one classify+route pass right now, instead of
    waiting for the background loop's next tick. Handy for demos/tests.
    """
    n_classified = worker.classify_pending(WORKER_BATCH_SIZE)
    n_routed = worker.route_classified(WORKER_BATCH_SIZE)
    return {"classified": n_classified, "routed": n_routed}


@app.post("/csv/poll-once")
def csv_poll_once():
    """Manually trigger one CSV scan right now instead of waiting for the timer."""
    added = csv_poller.poll_once(CSV_POLL_BATCH_SIZE)
    return {"enqueued": added}


# ---------------------------------------------------------------------------
# Frontend: single-page complaint portal (submit + track) served at /app
# ---------------------------------------------------------------------------
from fastapi.staticfiles import StaticFiles  # noqa: E402

_FRONTEND_DIR = os.path.join(PROJECT_ROOT, "frontend")
if os.path.isdir(_FRONTEND_DIR):
    app.mount("/app", StaticFiles(directory=_FRONTEND_DIR, html=True), name="frontend")