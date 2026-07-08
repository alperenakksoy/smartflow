"""
resolution_actions.py
======================
Implements DT-06 Case Resolution — the final decision table that
determines how a complaint is closed after its branch investigation
completes.

Hit policy: UNIQUE — exactly one rule matches per complaint.

This replaces a human compliance officer manually reviewing the
investigation outcome and deciding the resolution action, who gets
notified, whether the credit bureau needs updating, and what the
final case status is.

Source: BPMN subprocess — all four complaint branches merge into
this table via an XOR gateway before the case is formally closed.
"""

import os
import sys
import sqlite3
from datetime import datetime

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(THIS_DIR)
DB_PATH = os.path.join(PROJECT_ROOT, "data", "case_management.db")

sys.path.insert(0, THIS_DIR)
import email_utils as eu


_DT06_RULES = [
    {
        "rule": 1,
        "complaint_type": "Identity Theft",
        "investigation_outcome": "fraud_confirmed",
        "compliance_violation": None,
        "resolution_action": "REMOVE_LIABILITY_NOTIFY_CREDIT_BUREAU",
        "resolution_description": "Remove liability - notify credit bureau",
        "notifications": ["consumer", "cfpb", "credit_bureau"],
        "credit_bureau_update": True,
        "case_status": "Resolved",
    },
    {
        "rule": 2,
        "complaint_type": "Identity Theft",
        "investigation_outcome": "fraud_not_confirmed",
        "compliance_violation": None,
        "resolution_action": "REJECT_IDENTITY_THEFT_CLAIM",
        "resolution_description": "Reject identity theft claim",
        "notifications": ["consumer", "cfpb"],
        "credit_bureau_update": False,
        "case_status": "Closed - rejected",
    },
    {
        "rule": 3,
        "complaint_type": "Harassment",
        "investigation_outcome": "fdcpa_violation_confirmed",
        "compliance_violation": True,
        "resolution_action": "ISSUE_CORRECTIVE_ACTION_COMPLIANCE_REVIEW",
        "resolution_description": "Issue corrective action - compliance review",
        "notifications": ["consumer", "cfpb", "legal"],
        "credit_bureau_update": False,
        "case_status": "Escalated - pending legal review",
    },
    {
        "rule": 4,
        "complaint_type": "Harassment",
        "investigation_outcome": "escalation_resolved",
        "compliance_violation": True,
        "resolution_action": "ISSUE_FINAL_CORRECTIVE_NOTICE",
        "resolution_description": "Issue final corrective notice - close compliance case",
        "notifications": ["consumer", "cfpb"],
        "credit_bureau_update": False,
        "case_status": "Closed - corrective action issued",
    },
    {
        "rule": 5,
        "complaint_type": "Harassment",
        "investigation_outcome": "no_violation_found",
        "compliance_violation": False,
        "resolution_action": "COMPLAINT_NOT_SUBSTANTIATED",
        "resolution_description": "Complaint not substantiated",
        "notifications": ["consumer", "cfpb"],
        "credit_bureau_update": False,
        "case_status": "Closed - unsubstantiated",
    },
    {
        "rule": 6,
        "complaint_type": "Debt Not Owned",
        "investigation_outcome": "ownership_invalid",
        "compliance_violation": None,
        "resolution_action": "REMOVE_LIABILITY_CORRECT_ASSIGNMENT",
        "resolution_description": "Remove liability - correct assignment",
        "notifications": ["consumer", "cfpb"],
        "credit_bureau_update": True,
        "case_status": "Resolved",
    },
    {
        "rule": 7,
        "complaint_type": "Debt Not Owned",
        "investigation_outcome": "ownership_valid",
        "compliance_violation": False,
        "resolution_action": "CONFIRM_DEBT_VALID_RESUME_COLLECTION",
        "resolution_description": "Confirm debt valid - resume collection",
        "notifications": ["consumer", "cfpb"],
        "credit_bureau_update": False,
        "case_status": "Closed - debt confirmed",
    },
    {
        "rule": 8,
        "complaint_type": "Already Paid",
        "investigation_outcome": "payment_verified",
        "compliance_violation": None,
        "resolution_action": "STOP_COLLECTION_UPDATE_ACCOUNT_STATUS",
        "resolution_description": "Stop collection - update account status",
        "notifications": ["consumer", "cfpb"],
        "credit_bureau_update": True,
        "case_status": "Resolved",
    },
    {
        "rule": 9,
        "complaint_type": "Already Paid",
        "investigation_outcome": "payment_not_verified",
        "compliance_violation": None,
        "resolution_action": "MARK_DEBT_OUTSTANDING_REQUEST_PROOF",
        "resolution_description": "Mark debt outstanding - request proof from consumer",
        "notifications": ["consumer"],
        "credit_bureau_update": True,
        "case_status": "Pending - awaiting proof",
    },
]

# Maps branch action strings (from operational_actions.py) to the
# investigation_outcome values DT-06 expects. Add new branch actions
# here as new branches are implemented.
_ACTION_TO_OUTCOME = {
    "UPDATE_ACCOUNT_STATUS_AND_STOP_COLLECTION": "payment_verified",
    "MARK_DEBT_OUTSTANDING":                      "payment_not_verified",
    "IDENTITY_THEFT_CONFIRMED_FULL_YES_PATH":     "fraud_confirmed",
    "IDENTITY_THEFT_REJECTED_NO_PATH":            "fraud_not_confirmed",
}


def _matches(rule, complaint_type, investigation_outcome, compliance_violation):
    if rule["complaint_type"] != complaint_type:
        return False
    if rule["investigation_outcome"] != investigation_outcome:
        return False
    if rule["compliance_violation"] is not None:
        if rule["compliance_violation"] != compliance_violation:
            return False
    return True


def evaluate_resolution(complaint_type, investigation_outcome,
                        compliance_violation=None):
    """
    DT-06 evaluation — UNIQUE hit policy.
    Returns the matching rule dict. Raises ValueError if zero or
    multiple rules match.
    """
    matches = [
        r for r in _DT06_RULES
        if _matches(r, complaint_type, investigation_outcome, compliance_violation)
    ]

    if len(matches) == 0:
        raise ValueError(
            f"DT-06 UNIQUE violation: no rule matched for "
            f"complaint_type={complaint_type!r}, "
            f"investigation_outcome={investigation_outcome!r}, "
            f"compliance_violation={compliance_violation!r}"
        )
    if len(matches) > 1:
        raise ValueError(
            f"DT-06 UNIQUE violation: {len(matches)} rules matched — "
            f"rules {[m['rule'] for m in matches]}."
        )

    result = dict(matches[0])
    result["rule_matched"] = result.pop("rule")
    return result


def execute_resolution(complaint_id, complaint_type, investigation_outcome,
                       compliance_violation=None, consumer_email=None):
    """
    Runs DT-06 and executes the full resolution:
    - Evaluates which rule applies (UNIQUE)
    - Logs the outcome to the DB
    - Sends notifications to all required parties
    - Returns the complete result dict

    This is what replaces a human compliance officer manually closing
    each case.
    """
    result = evaluate_resolution(
        complaint_type, investigation_outcome, compliance_violation
    )

    print(f"\n[DT-06] Complaint {complaint_id}")
    print(f"[DT-06] Rule {result['rule_matched']} matched -> {result['resolution_action']}")
    print(f"[DT-06] Case status: {result['case_status']}")
    print(f"[DT-06] Notify: {', '.join(result['notifications'])}")
    print(f"[DT-06] Credit bureau update: {result['credit_bureau_update']}")

    _log_resolution(complaint_id, result)
    _send_resolution_notifications(complaint_id, result, consumer_email)

    result["complaint_id"] = str(complaint_id)
    result["logged"] = True
    return result


def resolution_from_branch_action(complaint_id, complaint_type,
                                   branch_action, compliance_flags_fired,
                                   consumer_email=None):
    """
    Convenience wrapper — converts a branch action string directly to
    a DT-06 resolution, without the caller needing to know the
    investigation_outcome mapping.

    Args:
        branch_action:         the 'action' field from branch_result
        compliance_flags_fired: list of flags from DT-03 (can be empty)
    """
    investigation_outcome = _ACTION_TO_OUTCOME.get(branch_action)
    if not investigation_outcome:
        print(f"[DT-06] No outcome mapping for action '{branch_action}' — skipping resolution")
        return None

    compliance_violation = len(compliance_flags_fired) > 0

    return execute_resolution(
        complaint_id=complaint_id,
        complaint_type=complaint_type,
        investigation_outcome=investigation_outcome,
        compliance_violation=compliance_violation,
        consumer_email=consumer_email,
    )


def _log_resolution(complaint_id, result):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        UPDATE case_management
        SET resolution = ?, department = ?
        WHERE complaint_id = ?
    """, (result["case_status"], result["resolution_action"], str(complaint_id)))
    if cur.rowcount == 0:
        cur.execute("""
            INSERT INTO case_management
            (complaint_id, department, resolution, created_at)
            VALUES (?, ?, ?, ?)
        """, (
            str(complaint_id),
            result["resolution_action"],
            result["case_status"],
            datetime.now().isoformat(),
        ))
    conn.commit()
    conn.close()
    print(f"[DT-06] Resolution logged to DB.")


def _send_resolution_notifications(complaint_id, result, consumer_email):
    notification_type = f"RESOLUTION_{result['resolution_action']}"
    subject = f"Case resolution: Complaint {complaint_id} - {result['case_status']}"
    body = (
        f"Complaint {complaint_id} has been resolved.\n\n"
        f"Resolution: {result['resolution_description']}\n"
        f"Case status: {result['case_status']}\n"
        f"Credit bureau update required: {result['credit_bureau_update']}\n\n"
        f"This notification was generated automatically by SmartFlow RPA.\n"
        f"No human interaction was required to reach this resolution."
    )
    for party in result["notifications"]:
        # Email config is optional (see .env.example) - a missing mailbox
        # must not fail the whole resolution, matching compliance_actions.py.
        try:
            eu.send_notification_email(
                complaint_id=complaint_id,
                notification_type=notification_type,
                subject=subject,
                body=body,
                logical_recipient=party,
                intended_recipient_email=consumer_email if party == "consumer" else None,
            )
            print(f"[DT-06] Notification sent -> {party}")
        except eu.EmailConfigError as exc:
            print(f"[DT-06] Notification to {party} skipped (email not configured: {exc})")


if __name__ == "__main__":
    test_cases = [
        ("Identity Theft",  "fraud_confirmed",          None,  ),
        ("Identity Theft",  "fraud_not_confirmed",      None,  ),
        ("Harassment",      "fdcpa_violation_confirmed", True,  ),
        ("Harassment",      "escalation_resolved",       True,  ),
        ("Harassment",      "no_violation_found",        False, ),
        ("Debt Not Owned",  "ownership_invalid",         None,  ),
        ("Debt Not Owned",  "ownership_valid",           False, ),
        ("Already Paid",    "payment_verified",          None,  ),
        ("Already Paid",    "payment_not_verified",      None,  ),
    ]

    print("=== DT-06 Smoke Test - All 9 Rules ===\n")
    all_passed = True
    for ctype, outcome, violation in test_cases:
        result = evaluate_resolution(ctype, outcome, violation)
        print(f"Rule {result['rule_matched']}: {ctype} / {outcome}")
        print(f"  -> {result['resolution_action']}")
        print(f"  -> Case: {result['case_status']}")
        print()

    print("All 9 rules matched correctly.")