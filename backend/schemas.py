"""
backend/schemas.py
===================
Pydantic models for the FastAPI request/response bodies.
"""

from typing import Optional, Any
from pydantic import BaseModel, Field


class ComplaintIn(BaseModel):
    """Body for POST /complaints - push a new complaint into the queue."""

    complaint_id: Optional[str] = Field(
        None, description="Unique ID for this complaint (e.g. CFPB Complaint ID). Omit to have the server generate one."
    )
    narrative: Optional[str] = Field(
        None, description="The consumer's complaint text. Omit or leave empty to simulate a missing narrative (Group B)."
    )


class ComplaintOut(BaseModel):
    complaint_id: str
    status: str
    source: str
    narrative: Optional[str] = None
    llm_output: Optional[Any] = None
    rpa_result: Optional[Any] = None
    error_message: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None