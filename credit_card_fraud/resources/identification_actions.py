"""
identification_actions.py
==========================
Implements DT-02 Identification Sub-Process actions. Controls document
collection and identity matching against bank records before the fraud
investigation begins.

DT-02 rules covered here (hit policy: UNIQUE):
    Rule 1: docs received + complete + ID matches bank -> Identity verified,
                                                          proceed to fraud
                                                          investigation
    Rule 2: docs received + complete + ID no match    -> Identity not verified,
                                                          close case
    Rule 3: docs received + incomplete                -> Re-request missing docs
                                                         (BPMN Send Task)
    Rule 4: docs not received + 14-day timer reached  -> Generate closure notice
    Rule 5: docs not received + timer not reached     -> Wait (timer continues)
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import email_utils as eu
import db_utils as db


REQUIRED_DOCUMENTS = ["government_id", "signed_dispute_form"]


def check_documents_completeness(documents_received):
    """
    Checks whether all required identity documents have been provided.

    Args:
        documents_received: dict mapping document name (str) to bool,
            e.g. {"government_id": True, "signed_dispute_form": False}

    Returns:
        dict with keys: complete (bool), missing_docs (list)
    """
    missing = [
        doc for doc in REQUIRED_DOCUMENTS
        if not documents_received.get(doc)
    ]
    return {
        "complete": len(missing) == 0,
        "missing_docs": missing,
    }


def verify_identity(complaint_id, documents_received, id_matches_bank_records):
    """
    Implements DT-02 Identity Verification (hit policy: UNIQUE).
    Called after document submission to determine whether identity
    is confirmed against bank records.

    Args:
        complaint_id:            the fraud case ID
        documents_received:      dict mapping doc name to bool
        id_matches_bank_records: bool - True if submitted ID and
                                 dispute form match the bank's records

    Returns:
        dict with keys: verification_result, next_action, missing_docs
    """
    completeness = check_documents_completeness(documents_received)

    if not completeness["complete"]:
        db.log_case_event(
            complaint_id,
            "DOCUMENTS_INCOMPLETE",
            f"Missing: {', '.join(completeness['missing_docs'])}",
        )
        return {
            "verification_result": "Incomplete",
            "next_action": "REQUEST_IDENTITY_DOCUMENTS",
            "missing_docs": completeness["missing_docs"],
        }

    if not id_matches_bank_records:
        db.update_fraud_case(
            complaint_id,
            case_status="CLOSED",
            resolution="Identity could not be verified against bank records",
        )
        db.log_case_event(
            complaint_id,
            "IDENTITY_NOT_VERIFIED",
            "Submitted ID and form do not match bank records - case closed",
        )
        return {
            "verification_result": "Not Verified",
            "next_action": "CLOSE_CASE_IDENTITY_FAILURE",
            "missing_docs": [],
        }

    db.log_case_event(
        complaint_id,
        "IDENTITY_VERIFIED",
        "Identity confirmed against bank records - proceeding to fraud investigation",
    )
    return {
        "verification_result": "Verified",
        "next_action": "PROCEED_TO_FRAUD_INVESTIGATION",
        "missing_docs": [],
    }


def request_identity_documents(complaint_id, missing_docs):
    """
    BPMN Send Task: 'Request identity documents'.
    Fires when DT-02 Rule 3 determines required documents are missing.
    Sends a real email to the test mailbox.
    """
    docs_list = "\n  - ".join(
        d.replace("_", " ").title() for d in missing_docs
    )
    subject = f"Identity documents required - Case {complaint_id}"
    body = (
        f"We are processing your fraud complaint (ID: {complaint_id}) "
        f"and require the following identity documents:\n\n"
        f"  - {docs_list}\n\n"
        f"Please submit the required documents within 14 days. "
        f"If we do not receive them in time, your case will be closed.\n\n"
        f"This is an automated message from the Fraud Complaints System."
    )

    send_result = eu.send_notification_email(
        complaint_id=complaint_id,
        notification_type="REQUEST_IDENTITY_DOCUMENTS",
        subject=subject,
        body=body,
        logical_recipient="consumer",
    )

    db.log_case_event(
        complaint_id,
        "REQUEST_IDENTITY_DOCUMENTS_SENT",
        f"Missing docs: {', '.join(missing_docs)}. "
        f"Email status: {send_result['status']}",
    )

    return {
        "complaint_id": str(complaint_id),
        "action": "REQUEST_IDENTITY_DOCUMENTS",
        "missing_docs": missing_docs,
        "email_result": send_result,
    }
