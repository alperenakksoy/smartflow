"""
classify.py
===========
Entry point for complaint classification. Replaces the previous version
which passed raw CFPB Issue/Sub-issue text straight through with no DT-1
logic. This version:

  1. Calls the LLM to read the narrative and produce a structured judgment
     (payment claim details, fraud assertion, confidence).
  2. Feeds that judgment into DT-1 (dt1_classifier.py) to get the actual
     sub-type: Identity Theft / Harassment / Debt Not Owed / Already Paid.
  3. Returns the full structured JSON output your professor's approved
     schema expects - NOT the old flat {product, issue, priority, sentiment}
     shape in mock_response.json, which has been retired.

If you don't have a live LLM endpoint wired in yet, use `mock_llm_call()`
below as a stand-in - it's deterministic and clearly marked as a mock so it
can't be mistaken for a real model call during a demo or code review.
"""

import json
import os
from dataclasses import asdict
from typing import Optional

from dt1_classifier import classify as dt1_classify, DT1Input, narrative_supports_payment_claim

# Set to True once a real LLM endpoint is wired in (e.g. OpenAI/Anthropic/local model).
USE_REAL_LLM = False


def mock_llm_call(narrative: str) -> dict:
    """
    Deterministic stand-in for the real LLM call, used until USE_REAL_LLM=True.
    Mirrors the shape a real LLM call should return: a read of the narrative
    text, NOT a pass-through of CFPB columns. This function does not look at
    Issue/Sub-issue at all - only the free text - same constraint the real
    LLM will have when reading the narrative.
    """
    text = (narrative or "").lower()

    asserts_fraud = any(
        w in text for w in ["identity theft", "fraudulent", "never opened", "not mine", "stolen identity"]
    )
    claim_present = narrative_supports_payment_claim(narrative)

    # crude confidence heuristic for the mock - a real LLM would return this directly
    confidence = 0.9 if claim_present else 0.4

    return {
        "asserts_fraud": asserts_fraud,
        "payment_claim_present": claim_present,
        "confidence": confidence,
    }


def real_llm_call(narrative: str) -> dict:
    """
    Placeholder for the real LLM integration. Wire this up to your actual
    API call (OpenAI/Anthropic/etc) once credentials and endpoint are ready.
    Must return the same dict shape as mock_llm_call() above.
    """
    raise NotImplementedError(
        "real_llm_call() is not wired in yet. Set USE_REAL_LLM=False and use "
        "mock_llm_call() until the API integration is ready."
    )


def classify_complaint(
    complaint_id: int,
    group_id: Optional[str],
    issue: str,
    sub_issue: Optional[str],
    narrative: Optional[str],
    company: str,
    state: str,
    sub_product: str,
    consent_provided: bool,
) -> dict:
    """
    Full classification pipeline for a single complaint row.
    Returns JSON matching the schema agreed with the RPA team
    (llm_output_schema.json).
    """

    # ---- guard: missing narrative or no consent -> block before calling LLM ----
    if not narrative or not isinstance(narrative, str) or len(narrative.strip()) < 10:
        return _blocked_result(complaint_id, group_id, reason="missing_narrative")

    if not consent_provided:
        return _blocked_result(complaint_id, group_id, reason="consent_not_provided")

    # ---- call LLM (mock or real) ----
    llm_call = mock_llm_call if not USE_REAL_LLM else real_llm_call
    llm_result = llm_call(narrative)

    # ---- run DT-1 using LLM's read of the narrative, not raw CFPB fields alone ----
    dt1_input = DT1Input(
        issue=issue,
        sub_issue=sub_issue,
        asserts_fraud=llm_result["asserts_fraud"],
        narrative_supports_claim=llm_result["payment_claim_present"],
    )
    dt1_result = dt1_classify(dt1_input)

    confidence = llm_result["confidence"]
    proceed = confidence >= 0.7 and dt1_result.sub_type != "Debt Not Owed" or not dt1_result.is_default

    output = {
        "complaint_id": int(complaint_id),
        "group_id": group_id,
        "sub_type_confidence": {
            "assigned_sub_type": dt1_result.sub_type,
            "confidence_score": round(confidence, 2),
        },
        "payment_claim": {
            "claim_present": llm_result["payment_claim_present"],
            "claim_summary": narrative.strip()[:200],
            "amount_claimed": None,
            "amount_is_placeholder": "{$" in narrative,
            "payment_date_claimed": None,
            "payment_date_is_placeholder": "XX/XX" in narrative,
            "payment_method": None,
        },
        "extracted_entities": {
            "company_name": company,
            "original_creditor": None,
            "consumer_state": state,
            "debt_sub_product": sub_product,
        },
        "routing_decision": {
            "proceed_to_rpa": bool(proceed) and dt1_result.sub_type == "Already Paid",
            "reason": "ok" if dt1_result.sub_type == "Already Paid" and confidence >= 0.7 else (
                "low_confidence" if confidence < 0.7 else
                "claim_not_supported" if dt1_result.is_default else
                "routed_to_other_branch"
            ),
        },
        "_dt1_debug": {
            "rule_matched": dt1_result.rule_matched,
            "is_default": dt1_result.is_default,
        },
    }
    return output


def _blocked_result(complaint_id, group_id, reason: str) -> dict:
    return {
        "complaint_id": int(complaint_id) if complaint_id is not None else None,
        "group_id": group_id,
        "sub_type_confidence": {
            # No sub-type can be determined without narrative text / consent.
            # Previously hardcoded to "Already Paid" as a placeholder - that
            # was misleading at full-dataset scale (it made ~2000 unclassifiable
            # rows look like real "Already Paid" classifications). Use an
            # explicit "Unclassified" value instead so routing and reporting
            # don't mistake a block for a classification.
            "assigned_sub_type": "Unclassified",
            "confidence_score": 0.0,
        },
        "payment_claim": {
            "claim_present": False,
            "claim_summary": "Cannot classify - " + reason,
            "amount_claimed": None,
            "amount_is_placeholder": False,
            "payment_date_claimed": None,
            "payment_date_is_placeholder": False,
            "payment_method": None,
        },
        "extracted_entities": {
            "company_name": "UNKNOWN",
            "original_creditor": None,
            "consumer_state": "UNKNOWN",
            "debt_sub_product": "UNKNOWN",
        },
        "routing_decision": {
            "proceed_to_rpa": False,
            "reason": reason,
        },
    }


if __name__ == "__main__":
    # Quick manual smoke test against one real row
    import pandas as pd

    df = pd.read_csv("data/test_set_final.csv")
    row = df[df["Complaint ID"] == 16732211].iloc[0]

    result = classify_complaint(
        complaint_id=row["Complaint ID"],
        group_id=row["group_id"],
        issue=row["Issue"],
        sub_issue=row["Sub-issue"],
        narrative=row["Consumer complaint narrative"],
        company=row["Company"],
        state=row["State"],
        sub_product=row["Sub-product"],
        consent_provided=(row["Consumer consent provided?"] == "Consent provided"),
    )
    print(json.dumps(result, indent=2))
