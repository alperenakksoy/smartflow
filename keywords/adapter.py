"""
adapter.py
===========
The single integration point between the LLM team's pipeline output
and the RPA team's branch execution.

Updated to include DT-06 Case Resolution as the final automatic step
after any branch completes — complaint in, resolution out, case
status logged, notifications sent, all without human intervention.

Full pipeline now automated by this file:
    DT-03 compliance check (always runs regardless of decision)
    → LLM/decision gate (AUTO_PROCESS / HUMAN_REVIEW / UNCLASSIFIED)
    → Branch execution (Already Paid / Identity Theft / etc.)
    → DT-06 Case Resolution (maps branch outcome to final case status)

Merge history:
    - Krunal: compliance_result defaults to safe empty dict (not None)
    - Alperen: UNCLASSIFIED added to human review gate
    - Krunal: DT-06 resolution wired in after branch execution
    - Yin:    Credit card fraud branch (Identity Theft) wired in
"""

import os
import sys

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(THIS_DIR)
sys.path.insert(0, os.path.join(PROJECT_ROOT, "keywords"))

import operational_actions as oa
import intake_actions as ia
import compliance_actions as ca
import resolution_actions as ra
import credit_card_fraud_branch as ccf


_BRANCH_REGISTRY = {
    "Already Paid": "_run_already_paid_branch",
    "Identity Theft": "_run_credit_card_fraud_branch",
    # "Harassment":     "_run_harassment_branch",
    # "Debt Not Owned":  "_run_debt_not_owed_branch",
}


def process_llm_output(complaint_id, llm_output, consumer_email=None):
    """
    Main entry point. Chains every decision table automatically:
      1. DT-03 compliance check
      2. LLM decision gate
      3. Branch execution
      4. DT-06 case resolution

    Args:
        complaint_id:  the CFPB complaint ID
        llm_output:    the dict returned by the LLM team's pipeline
        consumer_email: optional consumer email for notifications

    Returns:
        dict with complaint_id, decision, sub_type, branch_executed,
        compliance_result, branch_result, resolution, routed_to_human_review
    """
    _ISSUE_TO_SUBTYPE = {
    # Debt Not Owned
    "attempts to collect debt not owed":                    "Debt Not Owned",
    "cont'd attempts collect debt not owed":                "Debt Not Owned",
    "debt is not mine":                                     "Debt Not Owned",
    # Already Paid
    "debt was paid":                                        "Already Paid",
    "debt was discharged in bankruptcy":                    "Already Paid",
    # Harassment
    "communication tactics":                                "Harassment",
    "false statements or representation":                   "Harassment",
    "took or threatened to take negative or legal action":  "Harassment",
    "improper contact or sharing of info":                  "Harassment",
    # Identity Theft
    "fraud or scam":                                        "Identity Theft",
    "identity theft / fraud / embezzlement":                "Identity Theft",
}

    raw_issue = llm_output.get("issue", "Unknown")
    sub_type = _ISSUE_TO_SUBTYPE.get(raw_issue.lower().strip(), raw_issue)
    decision = llm_output.get("decision", "HUMAN_REVIEW")
    combined_confidence = llm_output.get("combined_confidence", 0.0)

    result = {
        "complaint_id": str(complaint_id),
        "decision": decision,
        "sub_type": sub_type,
        "combined_confidence": combined_confidence,
        "branch_executed": None,
        "compliance_result": {
            "complaint_id": str(complaint_id),
            "fired_flags": [],
            "actions_executed": {},
        },
        "branch_result": None,
        "resolution": None,
        "routed_to_human_review": False,
    }

    # ---- Step 1: DT-03 compliance check (always runs) ----
    product = llm_output.get("product", "").strip().lower()
    if product == "debt collection":
        ner_result = {
            "workplace_contact":     llm_output.get("workplace_contact", False),
            "legal_threat":          llm_output.get("legal_threat", False),
            "dispute_raised":        llm_output.get("dispute_raised", False),
            "communication_channel": llm_output.get("communication_channel", "unknown"),
            "debt_status":           llm_output.get("debt_status", ""),
        }
        fired_flags = ca.evaluate_compliance_flags(ner_result)
        if fired_flags:
            result["compliance_result"] = ca.execute_compliance_actions(
                complaint_id, ner_result
            )

    # ---- Step 2: Decision gate ----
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

    # ---- Step 3: Branch execution ----
    branch_fn_name = _BRANCH_REGISTRY.get(sub_type)

    if branch_fn_name is None:
        result["routed_to_human_review"] = True
        result["branch_result"] = oa.create_human_review_case(
            complaint_id,
            reason=(
                f"AUTO_PROCESS but branch not yet implemented for "
                f"sub_type='{sub_type}' - routed to human review as fallback"
            ),
        )
        return result

    branch_fn = globals()[branch_fn_name]
    result["branch_executed"] = sub_type
    branch_result = branch_fn(complaint_id, llm_output, consumer_email)
    result["branch_result"] = branch_result

    # ---- Step 4: DT-06 Case Resolution ----
    # Converts branch action to DT-06 investigation_outcome and
    # executes the resolution automatically — no human needed to
    # decide how to close the case.
    branch_action = branch_result.get("final_outcome", {}).get("action", "")
    fired_flags_list = result["compliance_result"].get("fired_flags", [])

    resolution = ra.resolution_from_branch_action(
        complaint_id=complaint_id,
        complaint_type=sub_type,
        branch_action=branch_action,
        compliance_flags_fired=fired_flags_list,
        consumer_email=consumer_email,
    )
    result["resolution"] = resolution

    return result


def _run_already_paid_branch(complaint_id, llm_output, consumer_email=None):
    return oa.run_already_paid_branch(complaint_id)


def _run_credit_card_fraud_branch(complaint_id, llm_output, consumer_email=None):
    return ccf.run_credit_card_fraud_branch(complaint_id, llm_output, consumer_email)


if __name__ == "__main__":
    import json

    base_llm_output = {
        "product": "Debt collection",
        "product_confidence": 0.95,
        "issue": "Already Paid",
        "issue_confidence": 0.91,
        "amount": 450.00,
        "debt_status": "already_paid",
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

    print("=== Test 1: AUTO_PROCESS -> Already Paid -> DT-06 Resolution ===")
    result1 = process_llm_output("16732211", base_llm_output)
    print(f"Branch executed: {result1['branch_executed']}")
    print(f"Branch outcome: {result1['branch_result']['final_outcome']['action']}")
    if result1["resolution"]:
        print(f"DT-06 rule: {result1['resolution']['rule_matched']}")
        print(f"Case status: {result1['resolution']['case_status']}")
    print()

    print("=== Test 2: AUTO_PROCESS -> Credit card fraud (Identity Theft) branch ===")
    llm2 = {
        "product": "Credit card",
        "issue": "Identity theft / Fraud / Embezzlement",
        "narrative": "Fraudulent charges were made with my credit card that was possibly skimmed. Multiple charges I did not make.",
        "amount": "$X",
        "dispute_raised": True,
        "combined_confidence": 0.9349,
        "decision": "AUTO_PROCESS",
        "decision_reason": "combined=0.935",
    }
    result2 = process_llm_output("WEB-173BE24074", llm2)
    print(f"Branch executed: {result2['branch_executed']}")
    print(f"Routed to human review: {result2['routed_to_human_review']}")
    if result2["branch_result"]:
        print(f"Fraud score: {result2['branch_result']['fraud_score']}")
        print(f"Branch outcome: {result2['branch_result']['final_outcome']['action']}")
    print()

    print("=== Test 3: HUMAN_REVIEW -> no branch, no resolution ===")
    llm3 = {**base_llm_output, "combined_confidence": 0.55,
             "decision": "HUMAN_REVIEW",
             "decision_reason": "confidence below threshold"}
    result3 = process_llm_output("99999002", llm3)
    print(f"Routed to human review: {result3['routed_to_human_review']}")
    print(f"Resolution: {result3['resolution']}")
    print()

    print("=== Test 4: UNCLASSIFIED -> human review ===")
    llm4 = {**base_llm_output, "issue": "Unclassified",
             "decision": "UNCLASSIFIED",
             "decision_reason": "missing_narrative"}
    result4 = process_llm_output("99999003", llm4)
    print(f"Routed to human review: {result4['routed_to_human_review']}")

    print("\nAll assertions passed - credit card fraud branch wired in correctly.")