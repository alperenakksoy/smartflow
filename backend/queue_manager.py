"""
queue_manager.py
================
Manages the complaint queue that bridges FastAPI backend and RPA.

Queue table: complaints_queue
  - complaint_id (primary key)
  - llm_output (JSON)
  - narrative (text)
  - status (PENDING, PROCESSING, COMPLETE, FAILED)
  - created_at (timestamp)
  - updated_at (timestamp)
  - error_message (optional)
  - rpa_result (optional JSON result from Robot Framework)

Robot Framework polls this queue every N seconds and processes complaints.
"""

import sqlite3
import json
from datetime import datetime
from typing import Dict, Any, Optional, List


def init_queue_table():
    """Create the complaints_queue table if it doesn't exist."""
    con = sqlite3.connect("case_management.db")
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


def enqueue_complaint(
    complaint_id: str,
    llm_output: Dict[str, Any],
    narrative: str
) -> bool:
    """
    Add a complaint to the queue for RPA processing.
    
    Args:
        complaint_id: unique complaint identifier
        llm_output: dict from smartflow_pipeline.py
        narrative: original complaint narrative text
    
    Returns:
        True on success, False on failure
    """
    try:
        con = sqlite3.connect("case_management.db")
        con.execute("""
            INSERT INTO complaints_queue (complaint_id, llm_output, narrative, status)
            VALUES (?, ?, ?, 'PENDING')
        """, (
            complaint_id,
            json.dumps(llm_output),
            narrative
        ))
        con.commit()
        con.close()
        print(f"[QUEUE] ✓ Enqueued complaint {complaint_id}")
        return True
    except Exception as e:
        print(f"[QUEUE] ✗ Failed to enqueue {complaint_id}: {str(e)}")
        return False


def get_pending_complaints(limit: int = 10) -> List[Dict[str, Any]]:
    """
    Get next N pending complaints from queue.
    Used by Robot Framework polling loop.
    
    Args:
        limit: max complaints to return per poll
    
    Returns:
        list of complaint dicts
    """
    try:
        con = sqlite3.connect("case_management.db")
        con.row_factory = sqlite3.Row
        rows = con.execute("""
            SELECT complaint_id, llm_output, narrative
            FROM complaints_queue
            WHERE status = 'PENDING'
            ORDER BY created_at ASC
            LIMIT ?
        """, (limit,)).fetchall()
        con.close()
        return [dict(row) for row in rows]
    except Exception as e:
        print(f"[QUEUE] ✗ Error reading queue: {str(e)}")
        return []


def mark_processing(complaint_id: str) -> bool:
    """Mark complaint as currently being processed."""
    try:
        con = sqlite3.connect("case_management.db")
        con.execute("""
            UPDATE complaints_queue
            SET status = 'PROCESSING', updated_at = CURRENT_TIMESTAMP
            WHERE complaint_id = ?
        """, (complaint_id,))
        con.commit()
        con.close()
        return True
    except Exception as e:
        print(f"[QUEUE] ✗ Failed to mark {complaint_id} as processing: {str(e)}")
        return False


def mark_complete(complaint_id: str, rpa_result: Dict[str, Any] = None) -> bool:
    """Mark complaint as successfully processed."""
    try:
        con = sqlite3.connect("case_management.db")
        con.execute("""
            UPDATE complaints_queue
            SET status = 'COMPLETE', 
                updated_at = CURRENT_TIMESTAMP,
                rpa_result = ?
            WHERE complaint_id = ?
        """, (
            json.dumps(rpa_result) if rpa_result else None,
            complaint_id
        ))
        con.commit()
        con.close()
        print(f"[QUEUE] ✓ Marked {complaint_id} as COMPLETE")
        return True
    except Exception as e:
        print(f"[QUEUE] ✗ Failed to mark {complaint_id} as complete: {str(e)}")
        return False


def mark_failed(complaint_id: str, error_message: str = None) -> bool:
    """Mark complaint as failed."""
    try:
        con = sqlite3.connect("case_management.db")
        con.execute("""
            UPDATE complaints_queue
            SET status = 'FAILED', 
                updated_at = CURRENT_TIMESTAMP,
                error_message = ?
            WHERE complaint_id = ?
        """, (error_message, complaint_id))
        con.commit()
        con.close()
        print(f"[QUEUE] ✗ Marked {complaint_id} as FAILED: {error_message}")
        return True
    except Exception as e:
        print(f"[QUEUE] ✗ Failed to mark {complaint_id} as failed: {str(e)}")
        return False


def get_queue_status() -> Dict[str, int]:
    """Get overall queue statistics."""
    try:
        con = sqlite3.connect("case_management.db")
        stats = con.execute("""
            SELECT status, COUNT(*) as count
            FROM complaints_queue
            GROUP BY status
        """).fetchall()
        con.close()
        return {row[0]: row[1] for row in stats}
    except Exception as e:
        print(f"[QUEUE] ✗ Error getting stats: {str(e)}")
        return {}


if __name__ == "__main__":
    # Quick test
    init_queue_table()
    
    test_complaint = {
        "complaint_id": "TEST_001",
        "product": "Credit Card",
        "issue": "Already paid",
        "priority": "HIGH",
        "decision": "AUTO_ROUTE",
        "combined_confidence": 0.95
    }
    
    enqueue_complaint("TEST_001", test_complaint, "I paid this debt already.")
    
    pending = get_pending_complaints()
    print(f"Pending complaints: {pending}")
    
    stats = get_queue_status()
    print(f"Queue stats: {stats}")