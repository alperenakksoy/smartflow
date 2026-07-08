"""
credit_card_fraud_branch.py
============================
Credit card fraud branch for the SmartFlow adapter.

This is the credit card equivalent of operational_actions.run_already_paid_branch.
It is called by adapter.py when a complaint is classified as
product='Credit card' with a fraud-related issue (sub_type='Identity Theft').

Like the Already Paid branch, this runs inside the fast adapter loop, so it
CANNOT run the interactive 14-day email loops (those require waiting for a
consumer reply and are demonstrated separately in the standalone credit card
fraud pipeline). Instead, this branch runs the fraud DECISION logic - DT-05
fraud risk scoring and DT-06 outcome determination - using signals derivable
from the LLM narrative analysis, and returns a resolution immediately.

It returns the same structure as run_already_paid_branch:
    { complaint_id, fraud_signals, fraud_score, ..., final_outcome: {action: ...} }
so adapter.py's DT-06 resolution step can consume final_outcome['action'].
"""

import os
import sys

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(THIS_DIR)

# Import the credit card fraud decision logic from the credit_card_fraud subfolder
FRAUD_RESOURCES = os.path.join(PROJECT_ROOT, "credit_card_fraud", "resources")
sys.path.insert(0, FRAUD_RESOURCES)

import fraud_investigation_actions as fia

# Reuse the shared operational_actions helpers for DB logging
import operational_actions as oa


# Narrative keywords that signal specific fraud risk factors.
# The LLM has already confirmed this is fraud; these refine the DT-05 inputs.
_LOST_STOLEN_KEYWORDS = [
    "stolen", "lost", "skimmed", "skimming", "physical card",
    "card was taken", "wallet",
]
_COMPROMISED_KEYWORDS = [
    "skimmed", "skimming", "cloned", "compromised", "data breach",
    "hacked", "phishing", "unauthorized",
]
_MULTIPLE_TX_KEYWORDS = [
    "multiple", "several", "many", "charges", "transactions",
    "repeated", "numerous",
]


def _derive_fraud_signals(llm_output):
    """
    Derives the five DT-05 fraud risk inputs from the LLM output and
    narrative. Where a signal cannot be determined from available data,
    a conservative default is used and recorded.

    Returns a dict of the five DT-05 inputs plus a card_compromised flag
    used by DT-06.
    """
    narrative = (llm_output.get("narrative", "") or "").lower()

    # Total amount - the LLM redacts specific amounts (e.g. "$X"), so we
    # cannot rely on it. Default to a conservative value; the standalone
    # email workflow collects the real amount. Where the LLM did provide a
    # numeric amount, use it.
    raw_amount = llm_output.get("amount", "")
    total_amount = 0.0
    try:
        # strip currency symbols and commas if present
        cleaned = str(raw_amount).replace("$", "").replace(",", "").strip()
        total_amount = float(cleaned)
    except (ValueError, TypeError):
        total_amount = 0.0

    card_lost_stolen = any(k in narrative for k in _LOST_STOLEN_KEYWORDS)
    card_compromised = any(k in narrative for k in _COMPROMISED_KEYWORDS)
    multiple_transactions = any(k in narrative for k in _MULTIPLE_TX_KEYWORDS)

    return {
        # DT-05 inputs
        "multiple_transactions":     multiple_transactions,
        "total_amount":              total_amount,
        "card_reported_lost_stolen": card_lost_stolen,
        "location_matches_profile":  True,   # unknown from narrative - conservative default (no penalty)
        "high_risk_merchant":        False,  # unknown from narrative - conservative default (no penalty)
        # DT-06 input
        "card_compromised":          card_compromised,
    }


def run_credit_card_fraud_branch(complaint_id, llm_output, consumer_email=None):
    """
    Runs the credit card fraud branch: DT-05 scoring -> DT-06 outcome.

    Mirrors operational_actions.run_already_paid_branch in shape and
    return structure so adapter.py can treat both branches identically.

    Args:
        complaint_id:   the complaint ID
        llm_output:     the LLM classification dict (product, issue,
                        narrative, amount, confidence, etc.)
        consumer_email: optional - not used here (email workflow is
                        standalone), accepted for adapter signature match

    Returns:
        dict with keys: complaint_id, fraud_signals, fraud_score,
        rules_fired, resolution_action, final_outcome
        (final_outcome.action is what adapter DT-06 consumes)
    """
    complaint_id = str(complaint_id)

    # Log that a fraud investigation case has been opened
    oa.create_fraud_case(
        complaint_id,
        description="Credit card fraud investigation opened from LLM auto-process",
    )

    # Derive DT-05 inputs from the LLM output/narrative
    signals = _derive_fraud_signals(llm_output)

    # ---- DT-05: Fraud risk scoring (COLLECT) ----
    case_data = {
        "multiple_transactions":     signals["multiple_transactions"],
        "total_amount":              signals["total_amount"],
        "card_reported_lost_stolen": signals["card_reported_lost_stolen"],
        "location_matches_profile":  signals["location_matches_profile"],
        "high_risk_merchant":        signals["high_risk_merchant"],
    }
    scoring = fia.calculate_fraud_score(case_data)
    fraud_score = scoring["fraud_score"]

    # ---- DT-06: Fraud investigation outcome (UNIQUE) ----
    outcome = fia.determine_fraud_outcome(
        complaint_id=complaint_id,
        fraud_score=fraud_score,
        total_amount=signals["total_amount"],
        card_compromised=signals["card_compromised"],
    )
    resolution_action = outcome["resolution_action"]

    # Execute the resolution (logs to the shared DB via fraud_investigation_actions)
    if resolution_action == "AUTOMATIC_REFUND":
        fia.process_automatic_refund(complaint_id, signals["total_amount"])
    elif resolution_action == "MANAGER_APPROVAL_AND_REFUND":
        fia.escalate_to_manager(complaint_id, signals["total_amount"])
    elif resolution_action == "PERMANENTLY_BLOCK_CARD_AND_ISSUE_REPLACEMENT":
        fia.block_card_and_issue_replacement(complaint_id)
    else:
        fia.reject_fraud_claim(complaint_id, fraud_score)

    # Return the same shape as run_already_paid_branch so the adapter's
    # DT-06 resolution step can read final_outcome['action'].
    return {
        "complaint_id":       complaint_id,
        "fraud_signals":      signals,
        "fraud_score":        fraud_score,
        "rules_fired":        scoring["rules_fired"],
        "resolution_action":  resolution_action,
        "final_outcome": {
            "action":       resolution_action,
            "fraud_score":  fraud_score,
            "description":  f"Credit card fraud resolved via DT-05/DT-06: {resolution_action} (score {fraud_score})",
        },
    }


if __name__ == "__main__":
    import json

    # Smoke test using the real complaint from the JSON you saw
    test_llm_output = {
        "product": "Credit card",
        "issue": "Identity theft / Fraud / Embezzlement",
        "narrative": "Fraudulent charges were made with my credit card that was possibly skimmed. Multiple charges I did not make.",
        "amount": "$X",
        "dispute_raised": True,
        "combined_confidence": 0.9349,
        "decision": "AUTO_PROCESS",
    }

    result = run_credit_card_fraud_branch("WEB-173BE24074", test_llm_output)
    print(json.dumps(result, indent=2, default=str))