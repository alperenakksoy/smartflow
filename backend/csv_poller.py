"""
backend/csv_poller.py
======================
Simulates "complaints arriving on their own" by watching a CSV file and
enqueueing any row not already in complaints_queue, every N seconds.

Point SOURCE_CSV at data/test_set_final.csv (or any CFPB-shaped CSV with
a "Complaint ID" and "Consumer complaint narrative" column) to replay the
dataset as if it were a live feed - useful for demos and for the
"automatically pull every X seconds" requirement without needing a real
upstream system.

This is one source among possibly several - POST /complaints (main.py)
is the other. Both just call db.enqueue_complaint(), so they can run
side by side without conflicting.
"""

import asyncio
import logging
import os

import pandas as pd

from . import db

logger = logging.getLogger("smartflow.csv_poller")

SOURCE_CSV = os.getenv(
    "CSV_SOURCE_PATH",
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "llm", "datasets", "group_A.csv"),
)

ID_COLUMN = "Complaint ID"
NARRATIVE_COLUMN = "Consumer complaint narrative"


def _load_unseen_rows(max_rows: int) -> list[dict]:
    if not os.path.exists(SOURCE_CSV):
        logger.warning("[CSV_POLLER] source file not found: %s", SOURCE_CSV)
        return []

    df = pd.read_csv(SOURCE_CSV, dtype=str)
    if ID_COLUMN not in df.columns or NARRATIVE_COLUMN not in df.columns:
        logger.error(
            "[CSV_POLLER] expected columns '%s' and '%s' not found in %s (got: %s)",
            ID_COLUMN, NARRATIVE_COLUMN, SOURCE_CSV, list(df.columns),
        )
        return []

    df = df[[ID_COLUMN, NARRATIVE_COLUMN]].dropna(subset=[ID_COLUMN]).head(max_rows * 20)
    rows = []
    for _, row in df.iterrows():
        rows.append({"complaint_id": str(row[ID_COLUMN]), "narrative": row[NARRATIVE_COLUMN]})
        if len(rows) >= max_rows:
            break
    return rows


def poll_once(max_new_per_poll: int = 10) -> int:
    """
    Scan the CSV for rows not yet in the queue and enqueue them.
    Returns the number of NEW complaints enqueued this call.
    enqueue_complaint() is idempotent (UNIQUE complaint_id), so repeatedly
    re-scanning the same CSV is safe - already-seen rows are silently skipped.
    """
    candidates = _load_unseen_rows(max_new_per_poll * 5)  # over-fetch, then filter
    added = 0
    for c in candidates:
        if added >= max_new_per_poll:
            break
        narrative = c["narrative"]
        # Missing/NaN narrative (pandas yields float nan, not a string) is a
        # valid case, not something to drop - smartflow_pipeline.run_pipeline()
        # has dedicated NO_NARRATIVE fallback logic (-> HUMAN_REVIEW) for
        # exactly this, matching the Group B test condition in the dataset.
        # Normalize to "" so it reaches that fallback path instead of being
        # silently skipped here.
        if not isinstance(narrative, str):
            narrative = ""
        if db.enqueue_complaint(c["complaint_id"], narrative, source="csv_poll"):
            added += 1
    if added:
        logger.info("[CSV_POLLER] enqueued %s new complaint(s) from %s", added, SOURCE_CSV)
    return added


async def run_forever(poll_interval: float = 10.0, max_new_per_poll: int = 10) -> None:
    logger.info(
        "CSV poller starting (every %ss, up to %s new/poll, source=%s)",
        poll_interval, max_new_per_poll, SOURCE_CSV,
    )
    while True:
        try:
            await asyncio.to_thread(poll_once, max_new_per_poll)
        except Exception:  # noqa: BLE001
            logger.exception("[CSV_POLLER] unexpected error")
        await asyncio.sleep(poll_interval)
