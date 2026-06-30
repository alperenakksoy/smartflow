import sqlite3
import os

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(THIS_DIR, "data", "case_management.db")

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS case_management (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id TEXT,
    department TEXT,
    priority TEXT,
    resolution TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

# ----------------------------------------------------------------
# Bridge table between the LLM pipeline and the RPA adapter.
# FastAPI (backend/) is the only thing that writes/reads this table:
#   - ingestion endpoints / CSV poller  -> INSERT status='PENDING'
#   - classify worker                   -> UPDATE status='CLASSIFIED', llm_output=...
#   - route worker (adapter.py)         -> UPDATE status='COMPLETE', rpa_result=...
# keywords/queue_poller.py (Robot Framework) can also read/write this
# table if you choose to drive routing from Robot instead of FastAPI.
# ----------------------------------------------------------------
cur.execute("""
CREATE TABLE IF NOT EXISTS complaints_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id TEXT UNIQUE,
    narrative TEXT,
    source TEXT DEFAULT 'api',
    status TEXT DEFAULT 'PENDING',
    llm_output TEXT,
    rpa_result TEXT,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

tables = [
    "fraud_cases",
    "compliance_cases",
    "debt_validation_cases",
    "merchant_review_tasks",
    "payment_review_tasks",
    "standard_review_tasks",
    "human_review_queue",
    "account_status_updates",
    "debt_marked_outstanding",
    "legal_escalation_cases",      # DT-03 Rule 2 - legal threat escalation
    "collection_suspensions",      # DT-03 Rule 3 - dispute-pending suspensions
]

for table in tables:
    cur.execute(f"""
    CREATE TABLE IF NOT EXISTS {table} (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        complaint_id TEXT,
        action_type TEXT,
        description TEXT,
        created_at TEXT
    )
    """)

# Audit trail for every real email sent (or attempted) by email_utils.py.
# Separate schema from the generic action tables above, since it tracks
# both the logical/intended recipient (per the BPMN workflow logic) and
# the actual test-mailbox recipient (per the safety constraint that no
# real consumer ever receives an email), plus delivery status.
cur.execute("""
CREATE TABLE IF NOT EXISTS notifications_sent (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id TEXT,
    notification_type TEXT,
    logical_recipient TEXT,
    actual_recipient TEXT,
    subject TEXT,
    status TEXT,
    sent_at TEXT
)
""")

conn.commit()
conn.close()

print("All workflow tables created successfully.")