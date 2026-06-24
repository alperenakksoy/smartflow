"""
setup_db.py
===========
Initialize case_management.db with all required tables.
Updated to include complaints_queue table for RPA polling.
"""

import sqlite3

def init_db():
    con = sqlite3.connect("case_management.db")
    
    # Results table (existing)
    con.execute("""
        CREATE TABLE IF NOT EXISTS results (
            complaint_id TEXT PRIMARY KEY,
            department_code TEXT,
            priority TEXT,
            source TEXT,
            mismatch_flagged BOOLEAN,
            human_review BOOLEAN,
            llm_output TEXT
        )
    """)
    
    # Queue table (NEW - for RPA polling)
    con.execute("""
        CREATE TABLE IF NOT EXISTS complaints_queue (
            complaint_id TEXT PRIMARY KEY,
            llm_output TEXT NOT NULL,
            narrative TEXT,
            status TEXT DEFAULT 'PENDING',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            error_message TEXT,
            rpa_result TEXT,
            retry_count INTEGER DEFAULT 0
        )
    """)
    
    con.commit()
    con.close()
    print("✓ Database initialized with results and complaints_queue tables")

if __name__ == "__main__":
    init_db()