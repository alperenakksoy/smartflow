"""
db_utils.py
============
Database setup and case management operations for the Credit Card Fraud
workflow. Creates and manages the SQLite database used by all action
modules for audit trails, case records, and notification logs.
"""

import sqlite3
import os
from datetime import datetime

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(THIS_DIR)
# Honor BACKEND_DB_PATH so this module writes to the SAME database file as
# backend/db.py and llm_complaint_loader.py - without this override, the
# automatic worker path (keywords/credit_card_fraud_branch.py, which reuses
# fraud_investigation_actions.py -> this module) would silently write to a
# second, disconnected case_management.db under credit_card_fraud/data/.
DB_PATH = os.getenv(
    "BACKEND_DB_PATH",
    os.path.join(PROJECT_ROOT, "data", "case_management.db"),
)


def setup_database():
    """
    Creates all tables required by the fraud workflow if they do not
    already exist. Safe to call multiple times (idempotent).
    """
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.executescript("""
        -- Named fraud_investigation_cases (not fraud_cases) to avoid
        -- colliding with the differently-shaped fraud_cases table that
        -- root setup_db.py creates in the same shared database.
        CREATE TABLE IF NOT EXISTS fraud_investigation_cases (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id    TEXT NOT NULL,
            case_status     TEXT NOT NULL,
            fraud_score     INTEGER,
            resolution      TEXT,
            created_at      TEXT NOT NULL,
            updated_at      TEXT
        );

        CREATE TABLE IF NOT EXISTS case_events (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id    TEXT NOT NULL,
            event_type      TEXT NOT NULL,
            description     TEXT,
            created_at      TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS notifications_sent (
        id                          INTEGER PRIMARY KEY AUTOINCREMENT,
        complaint_id                TEXT NOT NULL,
        notification_type           TEXT NOT NULL,
        logical_recipient           TEXT NOT NULL,
        intended_recipient_email    TEXT,
        actual_recipient            TEXT NOT NULL,
        subject                     TEXT,
        status                      TEXT NOT NULL,
        sent_at                     TEXT NOT NULL);
    """)

    conn.commit()
    conn.close()


def log_case_event(complaint_id, event_type, description=""):
    """Records a workflow event to the case_events audit table."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO case_events (complaint_id, event_type, description, created_at)
        VALUES (?, ?, ?, ?)
    """, (str(complaint_id), event_type, description, datetime.now().isoformat()))
    conn.commit()
    conn.close()


def create_fraud_case(complaint_id):
    """Inserts a new fraud case record with status OPEN."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO fraud_investigation_cases (complaint_id, case_status, created_at)
        VALUES (?, 'OPEN', ?)
    """, (str(complaint_id), datetime.now().isoformat()))
    conn.commit()
    conn.close()
    return "FRAUD_CASE_CREATED"


def update_fraud_case(complaint_id, case_status=None, fraud_score=None, resolution=None):
    """Updates an existing fraud case record."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    fields = []
    values = []

    if case_status is not None:
        fields.append("case_status = ?")
        values.append(case_status)
    if fraud_score is not None:
        fields.append("fraud_score = ?")
        values.append(fraud_score)
    if resolution is not None:
        fields.append("resolution = ?")
        values.append(resolution)

    fields.append("updated_at = ?")
    values.append(datetime.now().isoformat())
    values.append(str(complaint_id))

    cur.execute(
        f"UPDATE fraud_investigation_cases SET {', '.join(fields)} WHERE complaint_id = ?",
        values
    )
    conn.commit()
    conn.close()
    return "FRAUD_CASE_UPDATED"


if __name__ == "__main__":
    setup_database()
    print(f"Database initialised at: {DB_PATH}")
