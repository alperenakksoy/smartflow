"""
pipeline_keywords.py
====================
Robot Framework keyword library that runs the full credit card fraud
pipeline for ONE complaint pulled live from the complaints_queue table
(the real output of the LLM classification layer), then saves the
result as case_result.json for the Selenium robots to read.

This is the bridge between the Python decision/email logic and the
Robot Framework Selenium browser automation.

Add to your robot Settings:
    Library    ../resources/pipeline_keywords.py
"""

import sys
import os
import json

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THIS_DIR)

import llm_complaint_loader as lcl
import intake_actions as ia
import identification_actions as id_a
import transaction_actions as ta
import fraud_investigation_actions as fia
import email_loop_actions as ela
import db_utils as db

from robot.api.deco import keyword, library

PROJECT_ROOT = os.path.dirname(THIS_DIR)
OUTPUT_JSON = os.path.join(PROJECT_ROOT, "output", "case_result.json")


@library(scope="GLOBAL")
class pipeline_keywords:
    """Runs the full fraud pipeline for one CSV complaint and writes
    case_result.json for the Selenium robots."""

    @keyword("Process One Credit Card Complaint")
    def process_one_credit_card_complaint(self, complaint_id=None):
        """
        Loads a real credit card complaint written by the LLM pipeline
        into complaints_queue - either the one matching complaint_id, or
        (if complaint_id is not given) the latest credit card complaint
        in the queue - then runs it through the full fraud workflow and
        writes case_result.json.

        Returns a dict describing what happened, including whether the
        browser steps should run (only fraud cases that reach resolution
        produce a case_result.json worth showing).
        """
        db.setup_database()

        if complaint_id:
            complaint = lcl.load_one_by_id(complaint_id)
            if complaint is None:
                raise ValueError(
                    f"No credit card complaint found in complaints_queue "
                    f"for complaint_id={complaint_id!r}."
                )
        else:
            complaint = lcl.load_latest_credit_card_complaint()
            if complaint is None:
                raise ValueError(
                    "No credit card complaint available in complaints_queue. "
                    "Run the poller / LLM pipeline first."
                )

        complaint_id = complaint["complaint_id"]
        customer_id = complaint["consumer_id"]

        print(f"Processing complaint {complaint_id} "
              f"({complaint['complaint_type']})")

        # STEP 1 - DT-01 Intake & routing
        intake = ia.route_complaint(complaint)
        print(f"[DT-01] {intake['next_action']}")

        if intake["next_action"] == "ROUTE_TO_OTHER_DEPARTMENT":
            return {
                "run_browser": False,
                "result": "ROUTED_OTHER",
                "complaint_id": complaint_id,
                "message": "Not a fraud complaint - routed to other department",
            }

        # STEP 2 - Completeness email loop
        loop1 = ela.run_completeness_email_loop(
            complaint_id=complaint_id,
            missing_fields=["Card number"],
        )
        if loop1["loop_result"] == "TIMER_EXPIRED":
            ia.generate_closure_notice(complaint_id, "No response - case closed")
            return {"run_browser": False, "result": "CLOSED_TIMER",
                    "complaint_id": complaint_id,
                    "message": "No reply to information request"}

        card_number = loop1["data"].get("card_number", "")
        card_lost_stolen = loop1["data"].get("card_reported_lost_stolen", False)

        # STEP 3 - Identification email loop
        loop2 = ela.run_identification_email_loop(
            complaint_id=complaint_id,
            missing_docs=["government_id", "signed_dispute_form"],
        )
        if loop2["loop_result"] == "TIMER_EXPIRED":
            ia.generate_closure_notice(complaint_id, "No documents - case closed")
            return {"run_browser": False, "result": "CLOSED_TIMER",
                    "complaint_id": complaint_id,
                    "message": "No reply to document request"}

        card_compromised = loop2["data"].get("card_compromised", False)
        docs = {
            "government_id": loop2["data"].get("government_id", False),
            "signed_dispute_form": loop2["data"].get("signed_dispute_form", False),
        }
        identity = id_a.verify_identity(complaint_id, docs, True)
        if identity["next_action"] == "CLOSE_CASE_IDENTITY_FAILURE":
            ia.generate_closure_notice(complaint_id, "Identity not verified")
            return {"run_browser": False, "result": "CLOSED_IDENTITY",
                    "complaint_id": complaint_id,
                    "message": "Identity verification failed"}

        # STEP 4 - Transaction email loop
        loop3 = ela.run_transaction_email_loop(complaint_id=complaint_id)
        if loop3["loop_result"] == "TIMER_EXPIRED":
            ia.generate_closure_notice(complaint_id, "No transactions - case closed")
            return {"run_browser": False, "result": "CLOSED_TIMER",
                    "complaint_id": complaint_id,
                    "message": "No reply to transaction request"}

        tx_data = loop3["data"]
        total_amount = tx_data.get("total_amount", 0.0)
        multiple_transactions = tx_data.get("multiple_transactions", False)

        # STEP 5 - DT-05 Fraud risk scoring
        case_data = {
            "multiple_transactions":     multiple_transactions,
            "total_amount":              total_amount,
            "card_reported_lost_stolen": card_lost_stolen,
            "location_matches_profile":  False,
            "high_risk_merchant":        False,
        }
        scoring = fia.calculate_fraud_score(case_data)
        fraud_score = scoring["fraud_score"]
        print(f"[DT-05] Fraud score: {fraud_score}")

        # STEP 6 - DT-06 Fraud outcome
        outcome = fia.determine_fraud_outcome(
            complaint_id=complaint_id,
            fraud_score=fraud_score,
            total_amount=total_amount,
            card_compromised=card_compromised,
        )
        resolution = outcome["resolution_action"]
        print(f"[DT-06] Outcome: {resolution}")

        # Execute resolution
        if resolution == "AUTOMATIC_REFUND":
            fia.process_automatic_refund(complaint_id, total_amount)
        elif resolution == "MANAGER_APPROVAL_AND_REFUND":
            fia.escalate_to_manager(complaint_id, total_amount)
        elif resolution == "PERMANENTLY_BLOCK_CARD_AND_ISSUE_REPLACEMENT":
            fia.block_card_and_issue_replacement(complaint_id)
        else:
            fia.reject_fraud_claim(complaint_id, fraud_score)

        # STEP 7 - Final response
        fia.send_final_response(complaint_id, resolution, fraud_score)

        # Map resolution to browser flags
        block_card = (resolution == "PERMANENTLY_BLOCK_CARD_AND_ISSUE_REPLACEMENT")
        refund_required = resolution in [
            "AUTOMATIC_REFUND", "MANAGER_APPROVAL_AND_REFUND"
        ]

        decision_label = {
            "AUTOMATIC_REFUND": "Fraud Confirmed",
            "MANAGER_APPROVAL_AND_REFUND": "Fraud Confirmed",
            "PERMANENTLY_BLOCK_CARD_AND_ISSUE_REPLACEMENT": "Fraud Confirmed",
            "REJECT_FRAUD_CLAIM": "Fraud Rejected",
        }.get(resolution, "Reviewed")

        # Write case_result.json for the Selenium robots
        result = {
            "complaint_id":      str(complaint_id),
            "customer_id":       str(customer_id),
            "card_number":       card_number,
            "fraud_score":       fraud_score,
            "decision":          decision_label,
            "resolution_action": resolution,
            "total_amount":      total_amount,
            "card_compromised":  card_compromised,
            "block_card":        block_card,
            "replacement_card":  block_card,
            "refund_required":   refund_required,
            "case_status":       "CLOSED",
        }

        os.makedirs(os.path.dirname(OUTPUT_JSON), exist_ok=True)
        with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)

        print(f"Wrote case_result.json - browser steps will run")

        return {
            "run_browser": True,
            "result": resolution,
            "complaint_id": complaint_id,
            "block_card": block_card,
            "refund_required": refund_required,
            "message": f"Resolved: {resolution}",
        }
