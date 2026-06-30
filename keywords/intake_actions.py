"""
intake_actions.py
==================
Implements DT-01 Complaint Intake Validation actions. This is the first
module to wire a BPMN Send Task to a real outbound email via
email_utils.py, per the professor's instruction that notification steps
be actually implemented rather than simulated as a written file.

DT-01 rules covered here (see DecisionTables_RPA.docx for full table):
    Rule 2: narrative missing      -> Reject (no email - rejection is a
                                       case-status change, not a Send Task
                                       in the BPMN diagram)
    Rule 3: consumer ID missing    -> Request missing information (THIS
                                       is the Send Task this module
                                       implements)
    Rule 4: account number missing -> Proceed with warning (no email -
                                       optional field, processing continues)
    Rule 5: complaint type missing -> Request clarification, route to
                                       manual review
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import email_utils as eu


def validate_complaint_intake(complaint):
    """
    Implements DT-01 (hit policy: FIRST - first matching rule wins).

    Args:
        complaint: dict with keys narrative_present (bool),
            consumer_id_provided (bool), complaint_type_identified (bool),
            account_number_present (bool)

    Returns:
        dict with keys: validation_result, missing_fields (list),
        next_action
    """
    if not complaint["narrative_present"]:
        return {
            "validation_result": "Rejected",
            "missing_fields": ["Complaint narrative"],
            "next_action": "REJECT",
        }

    if not complaint["consumer_id_provided"]:
        return {
            "validation_result": "Incomplete",
            "missing_fields": ["Consumer ID (required)"],
            "next_action": "REQUEST_MISSING_INFORMATION",
        }

    if not complaint["complaint_type_identified"]:
        return {
            "validation_result": "Incomplete",
            "missing_fields": ["Complaint type"],
            "next_action": "REQUEST_CLARIFICATION_MANUAL_REVIEW",
        }

    if not complaint["account_number_present"]:
        return {
            "validation_result": "Incomplete (warning)",
            "missing_fields": ["Account number (optional)"],
            "next_action": "PROCEED_WITH_WARNING",
        }

    return {
        "validation_result": "Complete",
        "missing_fields": [],
        "next_action": "PROCEED_TO_LLM_CLASSIFICATION",
    }


def request_missing_information(complaint_id, missing_fields):
    """
    BPMN Send Task: 'Request missing information'.
    Fires when DT-01 Rule 3 (or Rule 5) determines required fields are
    absent. Sends a real email (routed to the test mailbox per project
    safety constraint - see email_utils.py docstring) and returns the
    send result for logging / the BPMN service task's output.
    """
    fields_list = ", ".join(missing_fields)
    subject = f"Additional information required - Complaint {complaint_id}"
    body = (
        f"We are processing complaint {complaint_id} and require the "
        f"following additional information before we can proceed:\n\n"
        f"  - {fields_list}\n\n"
        f"Please reply to this email with the missing details so we can "
        f"continue handling your complaint.\n\n"
        f"This is an automated message from the complaint intake system."
    )

    send_result = eu.send_notification_email(
        complaint_id=complaint_id,
        notification_type="REQUEST_MISSING_INFORMATION",
        subject=subject,
        body=body,
        logical_recipient="consumer",
    )

    return {
        "complaint_id": str(complaint_id),
        "action": "REQUEST_MISSING_INFORMATION",
        "missing_fields": missing_fields,
        "email_result": send_result,
    }


if __name__ == "__main__":
    # Smoke test - requires GMAIL_ADDRESS, GMAIL_APP_PASSWORD,
    # TEST_RECIPIENT_EMAIL to be set as environment variables first.
    test_complaint = {
        "narrative_present": True,
        "consumer_id_provided": False,
        "complaint_type_identified": True,
        "account_number_present": True,
    }
    validation = validate_complaint_intake(test_complaint)
    print("Validation result:", validation)

    if validation["next_action"] == "REQUEST_MISSING_INFORMATION":
        result = request_missing_information("TEST_001", validation["missing_fields"])
        print("Email send result:", result)
