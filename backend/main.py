"""
main.py
=======
Updated to enqueue complaints for RPA instead of calling HTTP endpoints.
"""

from fastapi import FastAPI
from schemas import ComplaintInput, PipelineResult, LLMOutput
from pipeline_llm import run_llm_pipeline
from pipeline_rules import run_rule_pipeline
from consistency import check_mismatch
from database import write_result, get_result
from queue_manager import enqueue_complaint, init_queue_table, get_queue_status

app = FastAPI()

# Initialize queue table on startup
@app.on_event("startup")
def startup():
    init_queue_table()
    print("[STARTUP] Queue table initialized")


@app.post("/analyze", response_model=PipelineResult)
def analyze(complaint: ComplaintInput):
    """
    Main LLM analysis endpoint.
    Processes complaint through LLM pipeline, then enqueues for RPA if AUTO_ROUTE.
    """
    
    # LLM pipeline
    llm = run_llm_pipeline(complaint)

    # Rule-based pipeline
    rule = run_rule_pipeline(complaint)

    # Mismatch = Group C detection
    mismatch = check_mismatch(llm["product"], rule["department_code"])

    # Human review if low confidence or mismatch
    human_review = llm["decision"] == "HUMAN_REVIEW" or mismatch

    result = PipelineResult(
        complaint_id=complaint.complaint_id,
        department_code=rule["department_code"] if human_review else llm_to_dept(llm["product"], llm["issue"]),
        priority=llm["priority"],
        llm_output=LLMOutput(
            product=llm["product"],
            issue=llm["issue"],
            priority=llm["priority"],
            sentiment="neutral",
            confidence=llm["combined_confidence"],
        ),
        rule_based_department=rule["department_code"],
        mismatch_flagged=mismatch,
        human_review=human_review,
        source="FALLBACK" if human_review else "LLM",
    )

    # Write to results database
    write_result(result)
    
    # ===== NEW: ENQUEUE FOR RPA IF AUTO_ROUTE =====
    if not human_review and llm["decision"] == "AUTO_ROUTE":
        enqueue_complaint(
            complaint_id=complaint.complaint_id,
            llm_output=llm,
            narrative=complaint.complaint_narrative or ""
        )
        print(f"[ANALYZE] ✓ Complaint {complaint.complaint_id} enqueued for RPA processing")
    else:
        reason = "HUMAN_REVIEW" if human_review else llm["decision"]
        print(f"[ANALYZE] ⊘ Complaint {complaint.complaint_id} not enqueued (reason: {reason})")
    # ===== END NEW =====
    
    return result


@app.get("/compare/{complaint_id}")
def compare(complaint_id: str):
    """Get previous analysis result."""
    return get_result(complaint_id)


@app.get("/health")
def health():
    """Health check endpoint."""
    return {"status": "ok"}


@app.get("/queue/status")
def queue_status_endpoint():
    """Get current queue statistics."""
    stats = get_queue_status()
    return {
        "queue_stats": stats,
        "message": "Robot Framework is polling this queue for pending complaints"
    }