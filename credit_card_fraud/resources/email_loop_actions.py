"""
email_loop_actions.py
======================
Full email send -> wait -> read -> continue loop for all three
sub-processes.

Loop 1 - Completeness:    card_number, card_reported_lost_stolen
Loop 2 - Identification:  government_id, signed_dispute_form,
                           card_compromised
Loop 3 - Transactions:    transaction details, total_amount,
                           multiple_transactions
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import email_utils as eu
import email_poller as ep
import db_utils as db

DEMO_TIMEOUT_SECONDS = int(os.environ.get("EMAIL_TIMEOUT_SECONDS", "1209600"))
MAX_ATTEMPTS = 3


# ---------------------------------------------------------------------------
# LOOP 1 — Completeness sub-process
# Asks for: card number, card reported lost or stolen
# ---------------------------------------------------------------------------

def run_completeness_email_loop(complaint_id, missing_fields):
    attempts = 0
    while attempts < MAX_ATTEMPTS:
        attempts += 1

        subject = (
            "Additional information required - Case "
            + str(complaint_id)
        )
        body = (
            "Dear Customer,\n\n"
            "We are processing your fraud complaint (ID: "
            + str(complaint_id) + ").\n\n"
            "Please REPLY TO THIS EMAIL and fill in the fields below:\n\n"
            "  Card number: [your 16-digit card number]\n"
            "  Card reported lost or stolen: yes / no\n\n"
            "Please respond within 14 days or your case will be closed.\n\n"
            "This is an automated message from the Fraud Complaints System."
        )

        eu.send_notification_email(
            complaint_id=complaint_id,
            notification_type="REQUEST_MISSING_INFORMATION",
            subject=subject,
            body=body,
            logical_recipient="consumer",
        )
        db.log_case_event(
            complaint_id,
            "COMPLETENESS_EMAIL_SENT",
            "Attempt " + str(attempts),
        )
        print(
            "[Completeness] Email sent (attempt "
            + str(attempts) + "). Waiting for reply..."
        )

        poll_result = ep.poll_for_reply(
            complaint_id=complaint_id,
            timeout_seconds=DEMO_TIMEOUT_SECONDS,
        )

        if poll_result["timed_out"]:
            db.log_case_event(
                complaint_id,
                "COMPLETENESS_TIMER_EXPIRED",
                "No reply after attempt " + str(attempts),
            )
            return {
                "loop_result": "TIMER_EXPIRED",
                "data": {},
                "attempts": attempts,
            }

        extracted = ep.extract_completeness_fields(poll_result["body"])
        db.log_case_event(
            complaint_id,
            "COMPLETENESS_REPLY_RECEIVED",
            "Fields found: " + str(extracted["fields_found"]),
        )

        if extracted.get("card_number"):
            db.log_case_event(
                complaint_id,
                "COMPLETENESS_RESOLVED",
                "Card number received. Lost/stolen: "
                + str(extracted.get("card_reported_lost_stolen", False)),
            )
            return {
                "loop_result": "COMPLETE",
                "data": extracted,
                "attempts": attempts,
            }

        print("[Completeness] Card number still missing. Re-requesting...")

    return {
        "loop_result": "TIMER_EXPIRED",
        "data": {},
        "attempts": attempts,
    }


# ---------------------------------------------------------------------------
# LOOP 2 — Identification sub-process
# Asks for: government ID, signed dispute form, card compromised
# ---------------------------------------------------------------------------

def run_identification_email_loop(complaint_id, missing_docs):
    attempts = 0
    while attempts < MAX_ATTEMPTS:
        attempts += 1

        subject = (
            "Identity documents required - Case "
            + str(complaint_id)
        )
        body = (
            "Dear Customer,\n\n"
            "We are processing your fraud complaint (ID: "
            + str(complaint_id) + ").\n\n"
            "Please REPLY TO THIS EMAIL and fill in the fields below:\n\n"
            "  Government ID: submitted\n"
            "  Signed Dispute Form: submitted\n"
            "  Card compromised: yes / no\n\n"
            "Important: If your card has been compromised, it will be\n"
            "permanently blocked and a replacement card will be issued\n"
            "automatically.\n\n"
            "Please respond within 14 days or your case will be closed.\n\n"
            "This is an automated message from the Fraud Complaints System."
        )

        eu.send_notification_email(
            complaint_id=complaint_id,
            notification_type="REQUEST_IDENTITY_DOCUMENTS",
            subject=subject,
            body=body,
            logical_recipient="consumer",
        )
        db.log_case_event(
            complaint_id,
            "IDENTIFICATION_EMAIL_SENT",
            "Attempt " + str(attempts),
        )
        print(
            "[Identification] Email sent (attempt "
            + str(attempts) + "). Waiting for reply..."
        )

        poll_result = ep.poll_for_reply(
            complaint_id=complaint_id,
            timeout_seconds=DEMO_TIMEOUT_SECONDS,
        )

        if poll_result["timed_out"]:
            db.log_case_event(
                complaint_id,
                "IDENTIFICATION_TIMER_EXPIRED",
                "No reply after attempt " + str(attempts),
            )
            return {
                "loop_result": "TIMER_EXPIRED",
                "data": {},
                "attempts": attempts,
            }

        extracted = ep.extract_identity_confirmation(poll_result["body"])
        db.log_case_event(
            complaint_id,
            "IDENTIFICATION_REPLY_RECEIVED",
            "Docs confirmed: " + str(extracted["fields_found"])
            + " | Card compromised: "
            + str(extracted.get("card_compromised", False)),
        )

        still_missing = [
            doc for doc in missing_docs
            if not extracted.get(doc, False)
        ]

        if not still_missing:
            db.log_case_event(
                complaint_id,
                "IDENTIFICATION_DOCS_CONFIRMED",
                "All documents confirmed. Card compromised: "
                + str(extracted.get("card_compromised", False)),
            )
            return {
                "loop_result": "COMPLETE",
                "data": extracted,
                "attempts": attempts,
            }

        missing_docs = still_missing
        print(
            "[Identification] Still missing: "
            + str(still_missing) + ". Re-requesting..."
        )

    return {
        "loop_result": "TIMER_EXPIRED",
        "data": {},
        "attempts": attempts,
    }


# ---------------------------------------------------------------------------
# LOOP 3 — Transaction retrieval sub-process
# Asks for: transaction details (date, merchant, amount, location)
# ---------------------------------------------------------------------------

def run_transaction_email_loop(complaint_id):
    attempts = 0
    while attempts < MAX_ATTEMPTS:
        attempts += 1

        subject = (
            "Disputed transaction details required - Case "
            + str(complaint_id)
        )
        body = (
            "Dear Customer,\n\n"
            "We are processing your fraud complaint (ID: "
            + str(complaint_id) + ").\n\n"
            "Please REPLY TO THIS EMAIL with your disputed transactions:\n\n"
            "  Transaction 1:\n"
            "  Date: YYYY-MM-DD\n"
            "  Merchant: [merchant name]\n"
            "  Amount: [amount e.g. 250.00]\n"
            "  Location: [city or country]\n\n"
            "  Transaction 2:\n"
            "  Date: YYYY-MM-DD\n"
            "  Merchant: [merchant name]\n"
            "  Amount: [amount e.g. 800.00]\n"
            "  Location: [city or country]\n\n"
            "Add as many transactions as needed.\n\n"
            "Please respond within 14 days or your case will be closed.\n\n"
            "This is an automated message from the Fraud Complaints System."
        )

        eu.send_notification_email(
            complaint_id=complaint_id,
            notification_type="REQUEST_TRANSACTION_INFORMATION",
            subject=subject,
            body=body,
            logical_recipient="consumer",
        )
        db.log_case_event(
            complaint_id,
            "TRANSACTION_EMAIL_SENT",
            "Attempt " + str(attempts),
        )
        print(
            "[Transactions] Email sent (attempt "
            + str(attempts) + "). Waiting for reply..."
        )

        poll_result = ep.poll_for_reply(
            complaint_id=complaint_id,
            timeout_seconds=DEMO_TIMEOUT_SECONDS,
        )

        if poll_result["timed_out"]:
            db.log_case_event(
                complaint_id,
                "TRANSACTION_TIMER_EXPIRED",
                "No reply after attempt " + str(attempts),
            )
            return {
                "loop_result": "TIMER_EXPIRED",
                "data": {"transactions": [], "count": 0},
                "attempts": attempts,
            }

        extracted = ep.extract_transaction_details(poll_result["body"])
        db.log_case_event(
            complaint_id,
            "TRANSACTION_REPLY_RECEIVED",
            str(extracted["count"]) + " transaction(s) extracted."
            + " Total: $" + str(extracted["total_amount"])
            + " | Multiple: " + str(extracted["multiple_transactions"]),
        )

        if extracted["transactions_provided"]:
            db.log_case_event(
                complaint_id,
                "TRANSACTION_DETAILS_CONFIRMED",
                str(extracted["count"]) + " transaction(s) confirmed",
            )
            return {
                "loop_result": "COMPLETE",
                "data": extracted,
                "attempts": attempts,
            }

        print("[Transactions] No valid transactions found. Re-requesting...")

    return {
        "loop_result": "TIMER_EXPIRED",
        "data": {"transactions": [], "count": 0},
        "attempts": attempts,
    }