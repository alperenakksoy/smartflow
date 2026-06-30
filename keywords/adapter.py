"""
adapter.py
===========
The single integration point between the LLM team's pipeline output
and the RPA team's branch execution. Neither team needs to change their
internal code when the integration is wired up - this file is the only
place where the two sides meet.

LLM team's output dict (as shared in group chat, 2026-06-23):
    {
        "product":               str,
        "product_confidence":    float,
        "issue":                 str,   # complaint sub-type:
                                        # "Identity Theft" / "Harassment" /
                                        # "Debt Not Owed" / "Already Paid" /
                                        # "Unclassified"
        "issue_confidence":      float,
        "amount":                float | None,
        "debt_status":           str | None,
        "workplace_contact":     bool,
        "legal_threat":          bool,
        "creditor_name":         str | None,
        "dispute_raised":        bool,
        "communication_channel": str,   # "phone"/"mail"/"in_person"/"unknown"
        "ner_confidence":        float,
        "priority":              str,
        "compliance_flags":      list,
        "combined_confidence":   float,
        "decision":              str,   # "AUTO_PROCESS" or "HUMAN_REVIEW"
        "decision_reason":       str,
    }

Usage:
    from adapter import process_llm_output
    result = process_llm_output(complaint_id, llm_output)

Merge history:
    - Krunal: fixed compliance_result defaulting to None when zero
      compliance flags fire (was crashing downstream code that reads
      result["compliance_result"]["fired_flags"]).
    - Alperen: added "UNCLASSIFIED" decision to the human review gate,
      to handle classify.py's blocked/unclassifiable complaints
      (missing narrative, no consent) which should also route to
      human review rather than attempting AUTO_PROCESS.
    Both fixes combined here - they don't conflict, both are needed.
"""

import os
import sys

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(THIS_DIR)
sys.path.insert(0, os.path.join(PROJECT_ROOT, "keywords"))

import operational_actions as oa
import intake_actions as ia
import compliance_actions as ca


# Maps the LLM team's issue field value to the RPA branch function.
# Add new branches here as they are implemented - this is the only
# place that needs updating when a new branch ships.
_BRANCH_REGISTRY = {
    "Already Paid": "_run_already_paid_branch",
    # "Identity Theft": "_run_identity_theft_branch",   # uncomment when built
    # "Harassment":     "_run_harassment_branch",        # uncomment when built
    # "Debt Not Owed":  "_run_debt_not_owed_branch",     # uncomment when built
}


def process_llm_output(complaint_id, llm_output, consumer_email=None):
    """
    Main entry point. Takes the LLM team's output dict for one complaint
    and executes the correct RPA branch (or routes to human review if
    decision == HUMAN_REVIEW or UNCLASSIFIED).

    Args:
        complaint_id: the CFPB complaint ID
        llm_output:   the dict returned by the LLM team's pipeline
        consumer_email: optional - the consumer's email address if
                        available (used for notification sends).
                        Not in the CFPB dataset by default (stripped
                        for privacy), so defaults to None.

    Returns:
        dict with keys:
            complaint_id, decision, sub_type, branch_executed,
            compliance_result (always a dict - fired_flags is [] if
                nothing fired, never None),
            branch_result (if AUTO_PROCESS and branch exists),
            routed_to_human_review (bool)
    """
    sub_type = llm_output.get("issue", "Unknown")
    decision = llm_output.get("decision", "HUMAN_REVIEW")
    combined_confidence = llm_output.get("combined_confidence", 0.0)

    result = {
        "complaint_id": str(complaint_id),
        "decision": decision,
        "sub_type": sub_type,
        "combined_confidence": combined_confidence,
        "branch_executed": None,
        # Default to a safe empty structure, never None - downstream
        # code (Robot Framework tests, other consumers) can always
        # safely read compliance_result["fired_flags"] without a
        # None-check, even when zero compliance flags fired.
        "compliance_result": {
            "complaint_id": str(complaint_id),
            "fired_flags": [],
            "actions_executed": {},
        },
        "branch_result": None,
        "routed_to_human_review": False,
    }

    # ---- Step 1: Run DT-03 compliance check regardless of decision ----
    # Compliance flags (FDCPA violations, legal threats, disputes) must
    # be actioned even for complaints that go to human review - these
    # are legal obligations, not just workflow choices.
    ner_result = {
        "workplace_contact":     llm_output.get("workplace_contact", False),
        "legal_threat":          llm_output.get("legal_threat", False),
        "dispute_raised":        llm_output.get("dispute_raised", False),
        "communication_channel": llm_output.get("communication_channel", "unknown"),
    }
    fired_flags = ca.evaluate_compliance_flags(ner_result)
    if fired_flags:
        result["compliance_result"] = ca.execute_compliance_actions(
            complaint_id, ner_result
        )

    # ---- Step 2: Gate on decision ----
    # HUMAN_REVIEW: low confidence, needs a human to confirm.
    # UNCLASSIFIED: classify.py blocked this complaint entirely
    # (missing narrative / no consent) - also can't be auto-processed.
    if decision in ("HUMAN_REVIEW", "UNCLASSIFIED"):
        human_review_result = oa.create_human_review_case(
            complaint_id,
            reason=(
                f"LLM decision={decision} - "
                f"combined_confidence={combined_confidence:.2f}, "
                f"reason={llm_output.get('decision_reason', 'not provided')}"
            ),
        )
        result["routed_to_human_review"] = True
        result["branch_result"] = human_review_result
        return result

    # ---- Step 3: AUTO_PROCESS - route to the correct branch ----
    branch_fn_name = _BRANCH_REGISTRY.get(sub_type)

    if branch_fn_name is None:
        # Branch exists in the decision table but RPA implementation
        # not yet built - route to human review rather than dropping
        # the complaint silently.
        result["routed_to_human_review"] = True
        result["branch_result"] = oa.create_human_review_case(
            complaint_id,
            reason=(
                f"AUTO_PROCESS but branch not yet implemented for "
                f"sub_type='{sub_type}' - routed to human review as fallback"
            ),
        )
        return result

    # Call the branch function
    branch_fn = globals()[branch_fn_name]
    result["branch_executed"] = sub_type
    result["branch_result"] = branch_fn(complaint_id, llm_output, consumer_email)
    return result


# ----------------------------------------------------------------
# Branch implementations - one private function per sub-type.
# Each receives the full llm_output dict so it can extract whatever
# fields it needs without the adapter having to pre-extract them.
# ----------------------------------------------------------------

def _run_already_paid_branch(complaint_id, llm_output, consumer_email=None):
    """Delegates to operational_actions.run_already_paid_branch()."""
    return oa.run_already_paid_branch(complaint_id)


# Stubs for branches not yet built - uncomment and implement as each
# branch ships. Keeping them here as stubs makes it obvious to any
# teammate reading this file what's left to do.

# def _run_identity_theft_branch(complaint_id, llm_output, consumer_email=None):
#     import identity_theft_actions as ita
#     return ita.run_identity_theft_branch(complaint_id, llm_output, consumer_email)

# def _run_harassment_branch(complaint_id, llm_output, consumer_email=None):
#     import harassment_actions as ha
#     return ha.run_harassment_branch(complaint_id, llm_output, consumer_email)

# def _run_debt_not_owed_branch(complaint_id, llm_output, consumer_email=None):
#     import debt_not_owed_actions as dna
#     return dna.run_debt_not_owed_branch(complaint_id, llm_output, consumer_email)


if __name__ == "__main__":
    # Smoke test using a synthetic LLM output dict matching the team's
    # confirmed output structure. Tests four routing paths:
    # AUTO_PROCESS with implemented branch, AUTO_PROCESS with unimplemented
    # branch, HUMAN_REVIEW, and UNCLASSIFIED.
    import json

    base_llm_output = {
        "product": "Debt collection",
        "product_confidence": 0.95,
        "issue": "Already Paid",
        "issue_confidence": 0.91,
        "amount": 450.00,
        "debt_status": "paid",
        "workplace_contact": False,
        "legal_threat": False,
        "creditor_name": "Test Bank",
        "dispute_raised": True,
        "communication_channel": "phone",
        "ner_confidence": 0.88,
        "priority": "HIGH",
        "compliance_flags": ["dispute_raised"],
        "combined_confidence": 0.91,
        "decision": "AUTO_PROCESS",
        "decision_reason": "All confidence scores above threshold",
    }

    print("=== Test 1: AUTO_PROCESS + Already Paid (implemented) ===")
    result1 = process_llm_output("16732211", base_llm_output)
    print(json.dumps(result1, indent=2, default=str))

    print("\n=== Test 2: AUTO_PROCESS + Identity Theft (not yet implemented) ===")
    llm_output_2 = {**base_llm_output, "issue": "Identity Theft"}
    result2 = process_llm_output("99999001", llm_output_2)
    print(json.dumps(result2, indent=2, default=str))

    print("\n=== Test 3: HUMAN_REVIEW (low confidence, zero compliance flags) ===")
    llm_output_3 = {
        **base_llm_output,
        "workplace_contact": False,
        "legal_threat": False,
        "dispute_raised": False,
        "communication_channel": "in_person_only_no_match",
        "combined_confidence": 0.55,
        "decision": "HUMAN_REVIEW",
        "decision_reason": "combined_confidence below threshold",
    }
    result3 = process_llm_output("99999002", llm_output_3)
    print(json.dumps(result3, indent=2, default=str))
    assert result3["compliance_result"]["fired_flags"] == [], "compliance_result should default to empty, not None"

    print("\n=== Test 4: UNCLASSIFIED (blocked by classify.py - missing narrative) ===")
    llm_output_4 = {
        **base_llm_output,
        "issue": "Unclassified",
        "combined_confidence": 0.0,
        "decision": "UNCLASSIFIED",
        "decision_reason": "missing_narrative",
    }
    result4 = process_llm_output("99999003", llm_output_4)
    print(json.dumps(result4, indent=2, default=str))
    assert result4["routed_to_human_review"] is True, "UNCLASSIFIED should route to human review"

    print("\nAll assertions passed - both fixes verified working together.")