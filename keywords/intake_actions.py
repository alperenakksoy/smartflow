"""
intake_actions.py
==================
Implements DT-01 Complaint Intake Validation actions.

DT-01 rules covered here:
    Rule 1: all fields present       -> Proceed to LLM classification
    Rule 2: narrative missing        -> Reject
    Rule 3: consumer ID missing      -> Request missing information (email)
    Rule 4: account number missing   -> Proceed with warning
    Rule 5: complaint type missing   -> Request clarification, manual review
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import email_utils as eu


def validate_complaint_intake(complaint):
    """
    Implements DT-01 (hit policy: FIRST - first matching rule wins).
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


def request_missing_information(complaint_id, missing_fields, consumer_email=None):
    """
    BPMN Send Task: 'Request missing information'.

    Args:
        complaint_id: the CFPB complaint ID
        missing_fields: list of missing field names
        consumer_email: the consumer's actual email address from their
            complaint record, if available. In production this WOULD be
            the real send-to address. Logged for audit purposes - the
            actual envelope recipient is controlled by email_utils.py.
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
        intended_recipient_email=consumer_email,
    )

    return {
        "complaint_id": str(complaint_id),
        "action": "REQUEST_MISSING_INFORMATION",
        "missing_fields": missing_fields,
        "email_result": send_result,
    }


if __name__ == "__main__":
    test_complaint = {
        "narrative_present": True,
        "consumer_id_provided": False,
        "complaint_type_identified": True,
        "account_number_present": True,
    }
    validation = validate_complaint_intake(test_complaint)
    print("Validation result:", validation)

    if validation["next_action"] == "REQUEST_MISSING_INFORMATION":
        result = request_missing_information(
            "TEST_001",
            validation["missing_fields"],
            consumer_email="test.consumer@example.com"
        )
        print("Email send result:", result)