"""
intake_actions.py
==================
Implements DT-01 Complaint Intake & Routing actions. This is the first
gateway in the main BPMN: determines if the complaint is fraud-related
and whether the required information is present.

DT-01 rules covered here (hit policy: UNIQUE):
    Rule 1: fraud complaint + info complete   -> Create fraud case,
                                                 route to Credit Card Dept.
    Rule 2: fraud complaint + info incomplete -> Request missing information
                                                 (BPMN Send Task - real email)
    Rule 3: non-fraud complaint type          -> Route to other department
    Rule 4: any complaint                     -> Publish to CFPB, create
                                                 CFPB case
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import email_utils as eu
import db_utils as db


FRAUD_KEYWORDS = [
    "fraud", "unauthorized", "not made by me", "not me", "stolen",
    "identity theft", "compromised", "unrecognized charge",
]


def classify_complaint_type(narrative, issue):
    """
    Checks whether a complaint is credit card fraud / identity theft
    based on issue field and narrative keywords.

    Returns: "FRAUD" or "OTHER"
    """
    text = f"{issue} {narrative}".lower()
    if any(k in text for k in FRAUD_KEYWORDS):
        return "FRAUD"
    return "OTHER"


def check_complaint_completeness(complaint):
    """
    Implements DT-01 completeness check (hit policy: UNIQUE).

    Args:
        complaint: dict with keys consumer_id (str), narrative (str),
            account_number (str), complaint_type (str),
            disputed_transactions (list)

    Returns:
        dict with keys: complete (bool), missing_fields (list)
    """
    missing = []

    if not complaint.get("consumer_id"):
        missing.append("Consumer ID")
    if not complaint.get("narrative"):
        missing.append("Complaint narrative")
    if not complaint.get("account_number"):
        missing.append("Account number")
    if not complaint.get("complaint_type"):
        missing.append("Complaint type")

    return {
        "complete": len(missing) == 0,
        "missing_fields": missing,
    }


def route_complaint(complaint):
    """
    Implements DT-01 Complaint Intake & Routing (hit policy: UNIQUE).
    First gateway in the main BPMN process.

    Args:
        complaint: dict with keys consumer_id, narrative, account_number,
            complaint_type, disputed_transactions

    Returns:
        dict with keys: complaint_type, routing_result, next_action,
        missing_fields, department
    """
    complaint_type = classify_complaint_type(
        complaint.get("narrative", ""),
        complaint.get("complaint_type", ""),
    )

    if complaint_type == "OTHER":
        db.log_case_event(
            complaint.get("consumer_id", "UNKNOWN"),
            "ROUTED_TO_OTHER_DEPT",
            "Non-fraud complaint routed to other department",
        )
        return {
            "complaint_type": "OTHER",
            "routing_result": "Non-fraud complaint",
            "next_action": "ROUTE_TO_OTHER_DEPARTMENT",
            "missing_fields": [],
            "department": "OTHER_DEPT",
        }

    completeness = check_complaint_completeness(complaint)

    if completeness["complete"]:
        db.create_fraud_case(complaint["consumer_id"])
        db.log_case_event(
            complaint["consumer_id"],
            "CASE_CREATED",
            "Fraud complaint complete - case created, routed to Credit Card Dept.",
        )
        return {
            "complaint_type": "FRAUD",
            "routing_result": "Complete",
            "next_action": "PROCEED_TO_IDENTIFICATION",
            "missing_fields": [],
            "department": "CREDIT_CARD_DEPT",
        }

    # Rule 2: fraud complaint but missing information
    db.log_case_event(
        complaint.get("consumer_id", "UNKNOWN"),
        "INFORMATION_INCOMPLETE",
        f"Missing: {', '.join(completeness['missing_fields'])}",
    )
    return {
        "complaint_type": "FRAUD",
        "routing_result": "Incomplete",
        "next_action": "REQUEST_MISSING_INFORMATION",
        "missing_fields": completeness["missing_fields"],
        "department": "CREDIT_CARD_DEPT",
    }


def request_missing_complaint_information(complaint_id, missing_fields):
    """
    BPMN Send Task: 'Request missing information' (completeness sub-process).
    Fires when DT-01 Rule 2 determines required fields are absent.
    Sends a real email to the test mailbox.
    """
    fields_list = "\n  - ".join(missing_fields)
    subject = f"Additional information required - Complaint {complaint_id}"
    body = (
        f"We are processing your fraud complaint (ID: {complaint_id}) "
        f"and require the following additional information before we can "
        f"proceed:\n\n  - {fields_list}\n\n"
        f"Please reply with the missing details so we can continue "
        f"handling your complaint. If we do not receive this information "
        f"within 14 days, your case will be closed.\n\n"
        f"This is an automated message from the Fraud Complaints System."
    )

    send_result = eu.send_notification_email(
        complaint_id=complaint_id,
        notification_type="REQUEST_MISSING_INFORMATION",
        subject=subject,
        body=body,
        logical_recipient="consumer",
    )

    db.log_case_event(
        complaint_id,
        "REQUEST_MISSING_INFORMATION_SENT",
        f"Missing fields: {', '.join(missing_fields)}. "
        f"Email status: {send_result['status']}",
    )

    return {
        "complaint_id": str(complaint_id),
        "action": "REQUEST_MISSING_INFORMATION",
        "missing_fields": missing_fields,
        "email_result": send_result,
    }


def generate_closure_notice(complaint_id, reason):
    """
    BPMN Send Task: 'Generate closure notice'.
    Fires when any 14-day timer expires without receiving required
    information (completeness, identification, or transaction sub-process).
    """
    subject = f"Your complaint has been closed - Case {complaint_id}"
    body = (
        f"We regret to inform you that your fraud complaint (ID: "
        f"{complaint_id}) has been closed.\n\n"
        f"Reason: {reason}\n\n"
        f"We did not receive the required information within 14 days. "
        f"If you wish to reopen your complaint, please contact us with "
        f"all required documentation.\n\n"
        f"This is an automated message from the Fraud Complaints System."
    )

    send_result = eu.send_notification_email(
        complaint_id=complaint_id,
        notification_type="GENERATE_CLOSURE_NOTICE",
        subject=subject,
        body=body,
        logical_recipient="consumer",
    )

    db.update_fraud_case(complaint_id, case_status="CLOSED", resolution=reason)
    db.log_case_event(
        complaint_id,
        "CASE_CLOSED",
        f"Closure reason: {reason}. Email status: {send_result['status']}",
    )

    return {
        "complaint_id": str(complaint_id),
        "action": "GENERATE_CLOSURE_NOTICE",
        "reason": reason,
        "email_result": send_result,
    }
