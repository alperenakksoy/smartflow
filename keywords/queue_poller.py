"""
queue_poller.py
===============
Robot Framework library that polls the backend queue and manages its state.
Provides keywords for Robot tests to interact with the complaints queue.

Used by monitor_and_route.robot to continuously process complaints.
"""

import os
import sys
import json
import sqlite3
from typing import Dict, Any, List

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from adapter import process_llm_output


# Backend database connection.
# Real DB lives at <project_root>/data/case_management.db (see setup_db.py
# and keywords/db_utils.py). This file lives in keywords/, so the correct
# relative default is "../data/case_management.db", not "../case_management.db".
# Override with BACKEND_DB_PATH if running from a different working directory
# (e.g. inside Docker, where backend/main.py sets this to an absolute path).
THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_DEFAULT_DB_PATH = os.path.join(THIS_DIR, "..", "data", "case_management.db")
BACKEND_DB_PATH = os.getenv("BACKEND_DB_PATH", _DEFAULT_DB_PATH)


class queue_poller:
    """Robot Framework keyword library for queue polling."""

    ROBOT_LIBRARY_SCOPE = "GLOBAL"

    def get_pending_complaints(self, limit: int = 5) -> List[Dict[str, Any]]:
        """
        Poll backend database for pending complaints.

        Args:
            limit: max complaints to fetch

        Returns:
            list of complaint dicts with keys: complaint_id, llm_output, narrative
        """
        try:
            con = sqlite3.connect(BACKEND_DB_PATH)
            con.row_factory = sqlite3.Row
            rows = con.execute("""
                SELECT complaint_id, llm_output, narrative
                FROM complaints_queue
                WHERE status = 'PENDING'
                ORDER BY created_at ASC
                LIMIT ?
            """, (limit,)).fetchall()
            con.close()

            complaints = [dict(row) for row in rows]
            print(f"[QUEUE_POLLER] Fetched {len(complaints)} pending complaints")
            return complaints

        except Exception as e:
            print(f"[QUEUE_POLLER] ✗ Error fetching complaints: {str(e)}")
            return []


    def process_complaint_through_adapter(
        self,
        complaint_id: str,
        llm_output_json: str,
        narrative: str = None
    ) -> Dict[str, Any]:
        """
        Call adapter.process_llm_output() to route complaint through RPA branches.

        Args:
            complaint_id: complaint ID
            llm_output_json: LLM output as JSON string (from queue)
            narrative: original complaint narrative (optional)

        Returns:
            result dict from adapter with branch execution results
        """
        try:
            # Parse JSON if string
            if isinstance(llm_output_json, str):
                llm_output = json.loads(llm_output_json)
            else:
                llm_output = llm_output_json

            # Call adapter's main entry point
            result = process_llm_output(complaint_id, llm_output)
            print(f"[QUEUE_POLLER] ✓ Processed complaint {complaint_id}")
            print(f"[QUEUE_POLLER] Decision: {result.get('decision')}, "
                  f"Branch: {result.get('branch_executed', 'N/A')}")
            return result

        except Exception as e:
            print(f"[QUEUE_POLLER] ✗ Error processing complaint: {str(e)}")
            import traceback
            traceback.print_exc()
            return {"error": str(e), "complaint_id": complaint_id}
    
    
    def mark_processing(self, complaint_id: str) -> bool:
        """Mark complaint as PROCESSING."""
        try:
            con = sqlite3.connect(BACKEND_DB_PATH)
            con.execute("""
                UPDATE complaints_queue
                SET status = 'PROCESSING', updated_at = CURRENT_TIMESTAMP
                WHERE complaint_id = ?
            """, (complaint_id,))
            con.commit()
            con.close()
            print(f"[QUEUE_POLLER] Marked {complaint_id} as PROCESSING")
            return True
        except Exception as e:
            print(f"[QUEUE_POLLER] ✗ Failed to mark processing: {str(e)}")
            return False
    
    
    def mark_complete(
        self,
        complaint_id: str,
        rpa_result: Dict[str, Any] = None
    ) -> bool:
        """Mark complaint as COMPLETE."""
        try:
            con = sqlite3.connect(BACKEND_DB_PATH)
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
            print(f"[QUEUE_POLLER] Marked {complaint_id} as COMPLETE")
            return True
        except Exception as e:
            print(f"[QUEUE_POLLER] ✗ Failed to mark complete: {str(e)}")
            return False
    
    
    def mark_failed(
        self,
        complaint_id: str,
        error_message: str = None
    ) -> bool:
        """Mark complaint as FAILED."""
        try:
            con = sqlite3.connect(BACKEND_DB_PATH)
            con.execute("""
                UPDATE complaints_queue
                SET status = 'FAILED',
                    updated_at = CURRENT_TIMESTAMP,
                    error_message = ?
                WHERE complaint_id = ?
            """, (error_message, complaint_id))
            con.commit()
            con.close()
            print(f"[QUEUE_POLLER] Marked {complaint_id} as FAILED")
            return True
        except Exception as e:
            print(f"[QUEUE_POLLER] ✗ Failed to mark failed: {str(e)}")
            return False
    
    
    def get_queue_statistics(self) -> Dict[str, int]:
        """Get queue statistics."""
        try:
            con = sqlite3.connect(BACKEND_DB_PATH)
            stats = con.execute("""
                SELECT status, COUNT(*) as count
                FROM complaints_queue
                GROUP BY status
            """).fetchall()
            con.close()
            result = {row[0]: row[1] for row in stats}
            print(f"[QUEUE_POLLER] Queue stats: {result}")
            return result
        except Exception as e:
            print(f"[QUEUE_POLLER] ✗ Error getting stats: {str(e)}")
            return {}