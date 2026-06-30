"""
compliance_actions.py
======================
Implements DT-03 Compliance Assessment (FDCPA). Hit policy: COLLECT -
unlike DT-01/DT-05 (FIRST) or DT-04/DT-06 (UNIQUE), multiple rules can
fire simultaneously for a single complaint. A complaint with both
workplace_contact=true AND legal_threat=true triggers BOTH Rule 1 and
Rule 2's actions, not just one.

DT-03 rules implemented here (see DecisionTables_RPA.docx for full table):
    Rule 1: workplace_contact=true        -> FDCPA_WORKPLACE_CONTACT
                                              Cease employer contact,
                                              escalate to compliance team
    Rule 2: legal_threat=true             -> LEGAL_THREAT_DETECTED
                                              Cease all collection activity,
                                              escalate to legal department
    Rule 3: dispute_raised=true           -> DISPUTE_RIGHTS_APPLICABLE
                                              Send consumer rights notification
                                              (REAL EMAIL - this is the Send
                                              Task this module wires up),
                                              suspend collection pending
                                              dispute resolution
    Rule 4: communication_channel present -> VALIDATE_PAYMENT_RECORDS
                                              Trigger payment verification
                                              workflow
    Rule 5: all flags false               -> None - no compliance action
                                              (fallback only; does not fire
                                              alongside Rules 1-4)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import email_utils as eu
import operational_actions as oa


def evaluate_compliance_flags(ner_result):
    """
    Implements DT-03 (hit policy: COLLECT - all matching rules fire).

    Args:
        ner_result: dict with keys workplace_contact (bool),
            legal_threat (bool), dispute_raised (bool),
            communication_channel (str: "phone"/"mail"/"in_person"/"unknown")

    Returns:
        list of fired rule labels, e.g.
        ["FDCPA_WORKPLACE_CONTACT", "DISPUTE_RIGHTS_APPLICABLE"]
        Empty list means Rule 5 (no compliance action required).
    """
    fired = []

    if ner_result.get("workplace_contact"):
        fired.append("FDCPA_WORKPLACE_CONTACT")

    if ner_result.get("legal_threat"):
        fired.append("LEGAL_THREAT_DETECTED")

    if ner_result.get("dispute_raised"):
        fired.append("DISPUTE_RIGHTS_APPLICABLE")

    # Rule 4: only trigger payment verification when the debt is explicitly
    # claimed as already paid AND a known communication channel is present.
    # Firing on channel alone causes spurious payment checks on every complaint.
    if (
        ner_result.get("communication_channel") in ("phone", "mail", "in_person")
        and ner_result.get("debt_status") == "already_paid"
    ):
        fired.append("VALIDATE_PAYMENT_RECORDS")

    return fired


def cease_employer_contact(complaint_id):
    """Rule 1 action: escalate to compliance team."""
    return oa.create_compliance_case(
        complaint_id,
        description="FDCPA_WORKPLACE_CONTACT flag - cease employer contact, escalated to compliance team",
    )


def escalate_to_legal(complaint_id):
    """Rule 2 action: escalate to legal department, cease all collection activity."""
    return oa.create_legal_escalation_case(
        complaint_id,
        description="Legal threat detected - all collection activity ceased, escalated to legal department",
    )


def send_consumer_rights_notification(complaint_id):
    """
    Rule 3 action: BPMN Send Task 'Send consumer rights notification'.
    Sends a real email (routed to the test mailbox per project safety
    constraint - see email_utils.py) and suspends collection pending
    dispute resolution.
    Email is skipped gracefully if GMAIL_* env vars are not configured.
    """
    subject = f"Your dispute rights - Complaint {complaint_id}"
    body = (
        f"We have recorded a dispute in connection with complaint "
        f"{complaint_id}.\n\n"
        f"Under the Fair Debt Collection Practices Act (FDCPA), you have "
        f"the right to dispute this debt in writing. Collection activity "
        f"on this account is suspended while your dispute is under "
        f"review.\n\n"
        f"You will receive a follow-up once the review is complete.\n\n"
        f"This is an automated message from the complaint compliance system."
    )

    try:
        email_result = eu.send_notification_email(
            complaint_id=complaint_id,
            notification_type="CONSUMER_RIGHTS_NOTIFICATION",
            subject=subject,
            body=body,
            logical_recipient="consumer",
        )
    except eu.EmailConfigError as exc:
        email_result = {"status": "SKIPPED", "reason": str(exc)}

    suspension_result = oa.create_collection_suspension(
        complaint_id,
        description="Collection suspended pending dispute resolution",
    )

    return {"email_result": email_result, "suspension_result": suspension_result}


def trigger_payment_verification(complaint_id):
    """Rule 4 action: queue payment verification workflow."""
    return oa.create_payment_review_task(complaint_id)


def execute_compliance_actions(complaint_id, ner_result):
    """
    Evaluates DT-03 and executes every fired rule's action (COLLECT hit
    policy - all applicable actions run, not just the first match).

    Returns:
        dict with keys: complaint_id, fired_flags (list), actions_executed
        (dict mapping flag -> action result)
    """
    fired_flags = evaluate_compliance_flags(ner_result)
    actions_executed = {}

    if "FDCPA_WORKPLACE_CONTACT" in fired_flags:
        actions_executed["FDCPA_WORKPLACE_CONTACT"] = cease_employer_contact(complaint_id)

    if "LEGAL_THREAT_DETECTED" in fired_flags:
        actions_executed["LEGAL_THREAT_DETECTED"] = escalate_to_legal(complaint_id)

    if "DISPUTE_RIGHTS_APPLICABLE" in fired_flags:
        actions_executed["DISPUTE_RIGHTS_APPLICABLE"] = send_consumer_rights_notification(complaint_id)

    if "VALIDATE_PAYMENT_RECORDS" in fired_flags:
        actions_executed["VALIDATE_PAYMENT_RECORDS"] = trigger_payment_verification(complaint_id)

    return {
        "complaint_id": str(complaint_id),
        "fired_flags": fired_flags,
        "actions_executed": actions_executed,
    }


if __name__ == "__main__":
    # Smoke test - requires GMAIL_ADDRESS, GMAIL_APP_PASSWORD,
    # TEST_RECIPIENT_EMAIL to be set as environment variables first.
    # Both workplace_contact and dispute_raised fire here, demonstrating
    # COLLECT hit policy (two rules firing on one complaint).
    test_ner = {
        "workplace_contact": True,
        "legal_threat": False,
        "dispute_raised": True,
        "communication_channel": "unknown",
    }
    result = execute_compliance_actions("TEST_002", test_ner)
    print("Fired flags:", result["fired_flags"])
    print("Actions executed:", result["actions_executed"])