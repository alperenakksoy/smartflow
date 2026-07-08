"""
backend/worker.py
==================
The actual LLM -> RPA bridge.

Two small steps, run on a timer in the background:

  1. classify_pending()
       PENDING complaints -> llm.smartflow_pipeline.run_pipeline(narrative)
       -> store result, flip status to CLASSIFIED

  2. route_classified()
       CLASSIFIED complaints -> keywords.adapter.process_llm_output(...)
       -> store result, flip status to COMPLETE (or FAILED)

This is intentionally two separate steps (not one) so a slow/cranky LLM
call never blocks routing of complaints that are already classified, and
so each step's failures are isolated and visible in the queue's
`error_message` column.

Neither llm/smartflow_pipeline.py nor keywords/adapter.py is modified -
this file just imports and calls them, exactly per the existing
"adapter.py is the single integration point" contract in keywords/adapter.py.
"""

import asyncio
import logging
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "llm"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "keywords"))

from . import db

logger = logging.getLogger("smartflow.worker")

# Imported lazily inside functions below (not at module import time) so
# that a missing Ollama connection / missing model doesn't crash the whole
# FastAPI app at startup - only the classify step fails, and it fails
# per-complaint with a logged error rather than killing the process.


def _classify_one(narrative: str) -> dict:
    from smartflow_pipeline import run_pipeline  # llm/smartflow_pipeline.py
    return run_pipeline(narrative)


def _route_one(complaint_id: str, llm_output: dict) -> dict:
    from adapter import process_llm_output  # keywords/adapter.py
    return process_llm_output(complaint_id, llm_output)


def classify_pending(batch_size: int = 5) -> int:
    """Run the LLM pipeline on PENDING complaints. Returns count processed."""
    pending = db.get_by_status("PENDING", limit=batch_size)
    for row in pending:
        complaint_id = row["complaint_id"]
        try:
            db.update_status(complaint_id, "CLASSIFYING")
            llm_output = _classify_one(row["narrative"])
            db.update_status(complaint_id, "CLASSIFIED", llm_output=llm_output)
            logger.info(
                "[CLASSIFY] %s -> product=%s issue=%s decision=%s",
                complaint_id, llm_output.get("product"), llm_output.get("issue"),
                llm_output.get("decision"),
            )
        except Exception as exc:  # noqa: BLE001 - one bad complaint must not kill the loop
            logger.exception("[CLASSIFY] failed for %s", complaint_id)
            db.update_status(complaint_id, "FAILED", error_message=f"classify error: {exc}")
    return len(pending)


def route_classified(batch_size: int = 5) -> int:
    """Run the RPA adapter on CLASSIFIED complaints. Returns count processed."""
    classified = db.get_by_status("CLASSIFIED", limit=batch_size)
    for row in classified:
        complaint_id = row["complaint_id"]
        try:
            import json
            llm_output = json.loads(row["llm_output"])
            llm_output["narrative"] = row.get("narrative", "")   # ← ADD THIS LINE
            rpa_result = _route_one(complaint_id, llm_output)
            db.update_status(complaint_id, "COMPLETE", rpa_result=rpa_result)
            logger.info(
                "[ROUTE] %s -> decision=%s branch=%s",
                complaint_id, rpa_result.get("decision"), rpa_result.get("branch_executed"),
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("[ROUTE] failed for %s", complaint_id)
            db.update_status(complaint_id, "FAILED", error_message=f"route error: {exc}")
    return len(classified)


async def run_forever(poll_interval: float = 3.0, batch_size: int = 5) -> None:
    """
    Background task: alternately classifies and routes every `poll_interval`
    seconds. Runs inside the FastAPI process via asyncio - no separate
    process or Robot Framework loop required.
    """
    logger.info("Worker loop starting (poll_interval=%ss, batch_size=%s)", poll_interval, batch_size)
    while True:
        try:
            n_classified = await asyncio.to_thread(classify_pending, batch_size)
            n_routed = await asyncio.to_thread(route_classified, batch_size)
            if n_classified or n_routed:
                logger.info("[WORKER] classified=%s routed=%s", n_classified, n_routed)
        except Exception:  # noqa: BLE001 - keep the loop alive no matter what
            logger.exception("[WORKER] unexpected error in worker loop")
        await asyncio.sleep(poll_interval)
