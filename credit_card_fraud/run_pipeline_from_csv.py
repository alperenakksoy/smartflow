"""
run_pipeline_from_csv.py
=========================
Runs the full credit card fraud workflow for a complaint that the LLM
classification layer has already written to complaints_queue
(case_management.db). Only Credit card complaints are processed - debt
collection complaints are filtered out automatically.

Usage:
    py run_pipeline_from_csv.py                     -> processes the latest
                                                        credit card complaint
                                                        in the live queue
    py run_pipeline_from_csv.py --id WEB-AEC5634C8D  -> processes one specific
                                                        complaint by id
    py run_pipeline_from_csv.py --json path.json     -> manual/dev override:
                                                        load from a static
                                                        JSON file instead of
                                                        the live queue
"""

import argparse
import sys
import os

sys.path.insert(0, "resources")

from resources import llm_complaint_loader as lcl
from resources import json_complaint_loader as jl
from resources import intake_actions as ia
from resources import identification_actions as id_a
from resources import transaction_actions as ta
from resources import fraud_investigation_actions as fia
from resources import email_loop_actions as ela
from resources import db_utils as db


def process_complaint(complaint):
    """
    Runs one complaint through the full fraud workflow:
    intake -> completeness -> identification -> transactions ->
    scoring -> outcome -> final response
    """
    complaint_id = complaint["complaint_id"]
    print("=" * 60)
    print(f"Processing complaint {complaint_id}")
    print(f"Issue: {complaint['complaint_type']}")
    print("=" * 60)

    # ------------------------------------------------------------------
    # STEP 1 - DT-01: Intake & routing
    # ------------------------------------------------------------------
    intake = ia.route_complaint(complaint)
    print(f"[DT-01] Routing: {intake['next_action']}")

    if intake["next_action"] == "ROUTE_TO_OTHER_DEPARTMENT":
        print("Not a fraud complaint - routed to other department. Done.")
        return {"complaint_id": complaint_id, "result": "ROUTED_OTHER"}

    # ------------------------------------------------------------------
    # STEP 2 - Completeness email loop (card number + lost/stolen)
    # ------------------------------------------------------------------
    print("[Loop 1] Requesting card number and lost/stolen status via email...")
    loop1 = ela.run_completeness_email_loop(
        complaint_id=complaint_id,
        missing_fields=["Card number"],
    )

    if loop1["loop_result"] == "TIMER_EXPIRED":
        ia.generate_closure_notice(
            complaint_id,
            "No response received within the required time - case closed",
        )
        return {"complaint_id": complaint_id, "result": "CLOSED_TIMER"}

    card_number = loop1["data"].get("card_number", "")
    card_lost_stolen = loop1["data"].get("card_reported_lost_stolen", False)
    print(f"[Loop 1] Card number received. Lost/stolen: {card_lost_stolen}")

    # ------------------------------------------------------------------
    # STEP 3 - Identification email loop (docs + card compromised)
    # ------------------------------------------------------------------
    print("[Loop 2] Requesting identity documents via email...")
    loop2 = ela.run_identification_email_loop(
        complaint_id=complaint_id,
        missing_docs=["government_id", "signed_dispute_form"],
    )

    if loop2["loop_result"] == "TIMER_EXPIRED":
        ia.generate_closure_notice(
            complaint_id,
            "No identity documents received within the required time - case closed",
        )
        return {"complaint_id": complaint_id, "result": "CLOSED_TIMER"}

    card_compromised = loop2["data"].get("card_compromised", False)

    # Verify identity with confirmed documents
    docs = {
        "government_id": loop2["data"].get("government_id", False),
        "signed_dispute_form": loop2["data"].get("signed_dispute_form", False),
    }
    identity = id_a.verify_identity(complaint_id, docs, True)
    print(f"[DT-03] Identity: {identity['verification_result']}")

    if identity["next_action"] == "CLOSE_CASE_IDENTITY_FAILURE":
        ia.generate_closure_notice(
            complaint_id,
            "Identity could not be verified - case closed",
        )
        return {"complaint_id": complaint_id, "result": "CLOSED_IDENTITY"}

    # ------------------------------------------------------------------
    # STEP 4 - Transaction email loop
    # ------------------------------------------------------------------
    print("[Loop 3] Requesting disputed transactions via email...")
    loop3 = ela.run_transaction_email_loop(complaint_id=complaint_id)

    if loop3["loop_result"] == "TIMER_EXPIRED":
        ia.generate_closure_notice(
            complaint_id,
            "No transaction details received within the required time - case closed",
        )
        return {"complaint_id": complaint_id, "result": "CLOSED_TIMER"}

    tx_data = loop3["data"]
    total_amount = tx_data.get("total_amount", 0.0)
    multiple_transactions = tx_data.get("multiple_transactions", False)
    print(f"[Loop 3] {tx_data['count']} transaction(s), total ${total_amount:.2f}")

    # ------------------------------------------------------------------
    # STEP 5 - DT-05: Fraud risk scoring (COLLECT)
    # ------------------------------------------------------------------
    case_data = {
        "multiple_transactions":     multiple_transactions,
        "total_amount":              total_amount,
        "card_reported_lost_stolen": card_lost_stolen,
        "location_matches_profile":  False,  # simulated - would come from CRM
        "high_risk_merchant":        False,  # simulated - would come from merchant DB
    }
    scoring = fia.calculate_fraud_score(case_data)
    print(f"[DT-05] Fraud score: {scoring['fraud_score']} "
          f"(rules fired: {scoring['rules_fired']})")

    # ------------------------------------------------------------------
    # STEP 6 - DT-06: Fraud outcome (UNIQUE)
    # ------------------------------------------------------------------
    outcome = fia.determine_fraud_outcome(
        complaint_id=complaint_id,
        fraud_score=scoring["fraud_score"],
        total_amount=total_amount,
        card_compromised=card_compromised,
    )
    print(f"[DT-06] Outcome: {outcome['resolution_action']}")

    # Execute resolution
    if outcome["resolution_action"] == "AUTOMATIC_REFUND":
        fia.process_automatic_refund(complaint_id, total_amount)
    elif outcome["resolution_action"] == "MANAGER_APPROVAL_AND_REFUND":
        fia.escalate_to_manager(complaint_id, total_amount)
    elif outcome["resolution_action"] == "PERMANENTLY_BLOCK_CARD_AND_ISSUE_REPLACEMENT":
        fia.block_card_and_issue_replacement(complaint_id)
    else:
        fia.reject_fraud_claim(complaint_id, scoring["fraud_score"])

    # ------------------------------------------------------------------
    # STEP 7 - Final response
    # ------------------------------------------------------------------
    fia.send_final_response(
        complaint_id,
        outcome["resolution_action"],
        scoring["fraud_score"],
    )
    print(f"[Final] Response sent to consumer and CFPB. Case complete.")

    return {
        "complaint_id":      complaint_id,
        "result":            outcome["resolution_action"],
        "fraud_score":       scoring["fraud_score"],
        "total_amount":      total_amount,
        "card_compromised":  card_compromised,
    }


def load_complaint(args):
    if args.json:
        print(f"[manual override] Reading complaint from {args.json} ...")
        complaint = jl.load_complaint_from_json(args.json)
        if complaint is None:
            print(f"No credit card complaint found in {args.json}.")
        return complaint

    if args.id:
        print(f"Reading complaint {args.id} from complaints_queue ...")
        complaint = lcl.load_one_by_id(args.id)
        if complaint is None:
            print(f"No credit card complaint found in complaints_queue "
                  f"for id={args.id}.")
        return complaint

    print("Reading latest credit card complaint from complaints_queue ...")
    complaint = lcl.load_latest_credit_card_complaint()
    if complaint is None:
        print("No credit card complaint available in complaints_queue yet.")
    return complaint


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", help="Process one specific complaint_id "
                                      "from the live complaints_queue.")
    parser.add_argument("--json", help="Manual/dev override: load a "
                                        "complaint from a static JSON file "
                                        "instead of the live queue.")
    args = parser.parse_args()

    db.setup_database()

    complaint = load_complaint(args)
    if complaint is None:
        return

    print(f"Loaded complaint {complaint['complaint_id']}.")
    print(f"Issue: {complaint['complaint_type']}")
    print(f"Narrative: {complaint['narrative'][:70]}...")
    print()

    result = process_complaint(complaint)

    print("=" * 60)
    print("PIPELINE SUMMARY")
    print("=" * 60)
    print(f"  {result['complaint_id']}: {result['result']}")


if __name__ == "__main__":
    main()