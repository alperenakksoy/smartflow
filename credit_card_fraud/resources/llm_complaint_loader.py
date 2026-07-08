"""
llm_complaint_loader.py
Loads credit card fraud complaints from the backend queue
(complaints_queue table in case_management.db) instead of group_A.csv.
"""

import os
import json
import sqlite3

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(THIS_DIR)

DB_PATH = os.getenv(
    "BACKEND_DB_PATH",
    os.path.join(PROJECT_ROOT, "data", "case_management.db"),
)


def _get_conn():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def _row_to_complaint(row):
    llm_output = {}
    if row["llm_output"]:
        try:
            llm_output = json.loads(row["llm_output"])
        except (json.JSONDecodeError, TypeError):
            llm_output = {}

    product = (llm_output.get("product") or "").strip()
    if product.lower() != "credit card":
        return None

    complaint_id = row["complaint_id"]
    return {
        "complaint_id":   complaint_id,
        "consumer_id":    f"CUST_{complaint_id}",
        "narrative":      row["narrative"] or "",
        "complaint_type": llm_output.get("issue", ""),
        "product":        product,
        "llm_output":     llm_output,
        "source":         "llm_queue",
    }


def load_one_by_id(complaint_id):
    con = _get_conn()
    try:
        row = con.execute(
            "SELECT * FROM complaints_queue WHERE complaint_id = ?",
            (str(complaint_id),),
        ).fetchone()
    finally:
        con.close()
    if row is None:
        return None
    return _row_to_complaint(row)


def load_latest_credit_card_complaint():
    con = _get_conn()
    try:
        rows = con.execute(
            "SELECT * FROM complaints_queue ORDER BY created_at DESC LIMIT 50"
        ).fetchall()
    finally:
        con.close()
    for row in rows:
        complaint = _row_to_complaint(row)
        if complaint is not None:
            return complaint
    return None


def load_all_credit_card_complaints(limit=None):
    con = _get_conn()
    try:
        rows = con.execute(
            "SELECT * FROM complaints_queue ORDER BY created_at DESC"
        ).fetchall()
    finally:
        con.close()
    complaints = []
    for row in rows:
        complaint = _row_to_complaint(row)
        if complaint is not None:
            complaints.append(complaint)
            if limit and len(complaints) >= limit:
                break
    return complaints


if __name__ == "__main__":
    print(f"Reading credit card complaints from: {DB_PATH}")
    print()
    complaints = load_all_credit_card_complaints()
    print(f"Found {len(complaints)} credit card complaint(s) in the queue:")
    for c in complaints:
        print(f"  - {c['complaint_id']}: {c['complaint_type']}")
        print(f"      narrative: {c['narrative'][:60]}...")
    print()
    latest = load_latest_credit_card_complaint()
    if latest:
        print(f"Latest credit card complaint: {latest['complaint_id']}")
    else:
        print("No credit card complaint in the queue yet.")