import os
import json
import sqlite3

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
# THIS_DIR = credit_card_fraud/resources
# go up 2 levels to reach repo root, then into data/
REPO_ROOT = os.path.dirname(os.path.dirname(THIS_DIR))
DB_PATH = os.getenv(
    "BACKEND_DB_PATH",
    os.path.join(REPO_ROOT, "data", "case_management.db"),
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
        "source":         "backend_db",
    }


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


def load_complaint_by_id(complaint_id):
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


if __name__ == "__main__":
    print(f"Reading from: {DB_PATH}")
    print()
    latest = load_latest_credit_card_complaint()
    if latest:
        print("Latest credit card complaint:")
        print(f"  ID:        {latest['complaint_id']}")
        print(f"  Issue:     {latest['complaint_type']}")
        print(f"  Narrative: {latest['narrative'][:70]}...")
    else:
        print("No credit card complaint found in the queue.")