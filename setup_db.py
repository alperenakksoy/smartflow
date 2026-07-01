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
    "legal_escalation_cases",
    "collection_suspensions",
    "identity_theft_cases",
    "credit_bureau_notifications",
    "account_closures",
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

cur.execute("""
CREATE TABLE IF NOT EXISTS notifications_sent (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id TEXT,
    notification_type TEXT,
    logical_recipient TEXT,
    intended_recipient_email TEXT,
    actual_recipient TEXT,
    subject TEXT,
    status TEXT,
    sent_at TEXT
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS closure_responses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id TEXT,
    resolution_label TEXT,
    generated_at TEXT,
    file_path TEXT
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS response_deadlines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id TEXT UNIQUE,
    deadline_date TEXT,
    status TEXT,
    created_at TEXT
)
""")

# complaints_queue — written by FastAPI/LLM team after classification,
# read by queue_poller.py and monitor_and_route.robot.
# source column added to match backend/main.py schema (FastAPI sets
# source='api' for POST /complaints and source='csv' for CSV poller).
cur.execute("""
CREATE TABLE IF NOT EXISTS complaints_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id TEXT UNIQUE,
    llm_output TEXT,
    narrative TEXT,
    status TEXT DEFAULT 'PENDING',
    source TEXT DEFAULT 'api',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    rpa_result TEXT,
    error_message TEXT
)
""")

conn.commit()
conn.close()
print("All workflow tables created successfully.")