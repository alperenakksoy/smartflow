"""
fraud_investigation_actions.py
================================
Implements DT-04 Fraud Risk Scoring and DT-05 Fraud Investigation Outcome.

DT-04 Fraud Risk Scoring (hit policy: COLLECT - all matching rules fire,
points accumulate):
    Rule 1: multiple_transactions = True       -> +20 pts
    Rule 2: total_amount > 1000                -> +20 pts
    Rule 3: card_reported_lost_or_stolen = True -> +30 pts
    Rule 4: location_matches_profile = False   -> +15 pts
    Rule 5: high_risk_merchant = True          -> +15 pts
    Maximum possible score: 100 pts
    Fraud flag threshold: score > 70

DT-05 Fraud Investigation Outcome (hit policy: UNIQUE):
    Rule 1: score > 70 + amount <= 1000 + any card status  -> Automatic refund
    Rule 2: score > 70 + amount > 1000 + card NOT compromised -> Manager
                                                                 approval + refund
    Rule 3: score > 70 + amount > 1000 + card compromised  -> Permanently block
                                                               card + issue
                                                               replacement
    Rule 4: score <= 70 (any)                              -> Reject fraud claim
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import email_utils as eu
import db_utils as db


FRAUD_SCORE_THRESHOLD = 70


# ---------------------------------------------------------------------------
# DT-04  Fraud Risk Scoring  (COLLECT - all matching rules fire)
# ---------------------------------------------------------------------------

def retrieve_transaction_location(transactions):
    """
    BPMN task: 'Retrieve transaction location'.
    Placeholder representing the system call to fetch geo-location data
    for each disputed transaction. In production this would call a
    card-network API; here it returns the location data already present
    in the transaction records.
    """
    return [t.get("location", "UNKNOWN") for t in transactions]


def retrieve_customer_location_profile(complaint_id):
    """
    BPMN task: 'Retrieve customer location profile'.
    Placeholder representing the lookup of the customer's typical
    transaction location history from the bank's CRM.
    In production this would call an internal profile service.
    """
    db.log_case_event(
        complaint_id,
        "CUSTOMER_PROFILE_RETRIEVED",
        "Customer location profile fetched from CRM",
    )
    return {"complaint_id": complaint_id, "profile_retrieved": True}


def retrieve_merchant_information(transactions):
    """
    BPMN task: 'Retrieve merchant information'.
    Placeholder representing the lookup of merchant risk category from
    the bank's merchant database or a card-network feed.
    """
    return [t.get("merchant_category", "UNKNOWN") for t in transactions]


def calculate_fraud_score(case_data):
    """
    Implements DT-04 Fraud Risk Scoring (hit policy: COLLECT).
    All matching rules fire independently; points accumulate.

    Args:
        case_data: dict with keys:
            multiple_transactions     (bool)
            total_amount              (float)
            card_reported_lost_stolen (bool)
            location_matches_profile  (bool)
            high_risk_merchant        (bool)

    Returns:
        dict with keys: fraud_score (int), rules_fired (list of str),
        points_breakdown (list of dicts)
    """
    score = 0
    rules_fired = []
    breakdown = []

    # Rule 1 - multiple transactions
    if case_data.get("multiple_transactions"):
        score += 20
        rules_fired.append("MULTIPLE_TRANSACTIONS")
        breakdown.append({"rule": "Multiple transactions", "points": 20})

    # Rule 2 - high total amount
    if case_data.get("total_amount", 0) > 1000:
        score += 20
        rules_fired.append("HIGH_TOTAL_AMOUNT")
        breakdown.append({"rule": "Total amount > $1,000", "points": 20})

    # Rule 3 - card reported lost/stolen (highest single weight)
    if case_data.get("card_reported_lost_stolen"):
        score += 30
        rules_fired.append("CARD_REPORTED_LOST_STOLEN")
        breakdown.append({"rule": "Card reported lost/stolen", "points": 30})

    # Rule 4 - location does NOT match customer profile
    if not case_data.get("location_matches_profile", True):
        score += 15
        rules_fired.append("LOCATION_MISMATCH")
        breakdown.append({"rule": "Location does not match profile", "points": 15})

    # Rule 5 - high-risk merchant
    if case_data.get("high_risk_merchant"):
        score += 15
        rules_fired.append("HIGH_RISK_MERCHANT")
        breakdown.append({"rule": "High-risk merchant", "points": 15})

    return {
        "fraud_score": score,
        "rules_fired": rules_fired,
        "points_breakdown": breakdown,
    }


# ---------------------------------------------------------------------------
# DT-05  Fraud Investigation Outcome  (UNIQUE)
# ---------------------------------------------------------------------------

def determine_fraud_outcome(complaint_id, fraud_score, total_amount,
                             card_compromised):
    """
    Implements DT-05 Fraud Investigation Outcome (hit policy: UNIQUE).
    First matching rule wins.

    Args:
        complaint_id:     the fraud case ID
        fraud_score:      int from calculate_fraud_score
        total_amount:     float - total disputed amount in USD
        card_compromised: bool - True if card is confirmed compromised

    Returns:
        dict with keys: outcome_rule, resolution_action, next_action
    """
    # Rule 4: score too low - reject before checking amount / card status
    if fraud_score <= FRAUD_SCORE_THRESHOLD:
        db.log_case_event(
            complaint_id,
            "FRAUD_CLAIM_REJECTED",
            f"Fraud score {fraud_score} <= threshold {FRAUD_SCORE_THRESHOLD}",
        )
        return {
            "outcome_rule": "RULE_4_REJECT",
            "resolution_action": "REJECT_FRAUD_CLAIM",
            "next_action": "REJECT_FRAUD",
        }

    # Rules 1-3: score above threshold
    if total_amount <= 1000:
        # Rule 1: automatic refund
        db.log_case_event(
            complaint_id,
            "AUTOMATIC_REFUND",
            f"Score {fraud_score} > {FRAUD_SCORE_THRESHOLD}, "
            f"amount ${total_amount:.2f} <= $1,000",
        )
        return {
            "outcome_rule": "RULE_1_AUTO_REFUND",
            "resolution_action": "AUTOMATIC_REFUND",
            "next_action": "PROCESS_AUTOMATIC_REFUND",
        }

    if not card_compromised:
        # Rule 2: manager approval required for high-value, non-compromised card
        db.log_case_event(
            complaint_id,
            "MANAGER_APPROVAL_REQUIRED",
            f"Score {fraud_score} > {FRAUD_SCORE_THRESHOLD}, "
            f"amount ${total_amount:.2f} > $1,000, card not compromised",
        )
        return {
            "outcome_rule": "RULE_2_MANAGER_APPROVAL",
            "resolution_action": "MANAGER_APPROVAL_AND_REFUND",
            "next_action": "ESCALATE_TO_MANAGER",
        }

    # Rule 3: high-value + card compromised -> permanent block + replacement
    db.log_case_event(
        complaint_id,
        "CARD_BLOCKED_REPLACEMENT_ISSUED",
        f"Score {fraud_score} > {FRAUD_SCORE_THRESHOLD}, "
        f"amount ${total_amount:.2f} > $1,000, card compromised",
    )
    return {
        "outcome_rule": "RULE_3_BLOCK_AND_REPLACE",
        "resolution_action": "PERMANENTLY_BLOCK_CARD_AND_ISSUE_REPLACEMENT",
        "next_action": "BLOCK_CARD_ISSUE_REPLACEMENT",
    }


def process_automatic_refund(complaint_id, amount):
    """BPMN task: 'Automatic refund'. Executes low-value fraud refund."""
    db.update_fraud_case(
        complaint_id,
        case_status="RESOLVED",
        resolution=f"Automatic refund of ${amount:.2f} issued",
    )
    db.log_case_event(
        complaint_id, "REFUND_PROCESSED",
        f"Automatic refund of ${amount:.2f} processed",
    )
    return {"action": "AUTOMATIC_REFUND", "amount": amount, "status": "PROCESSED"}


def escalate_to_manager(complaint_id, amount):
    """
    BPMN task: 'Manager approval + refund'.
    Creates a manager review task for high-value fraud cases where the
    card has not been confirmed compromised.
    """
    db.log_case_event(
        complaint_id,
        "MANAGER_ESCALATION_CREATED",
        f"Manager review task created for ${amount:.2f} refund approval",
    )
    return {
        "action": "MANAGER_APPROVAL_AND_REFUND",
        "amount": amount,
        "status": "PENDING_MANAGER_APPROVAL",
    }


def block_card_and_issue_replacement(complaint_id):
    """
    BPMN task: 'Permanently Block Card + Issue Replacement'.
    Fires for Rule 3: high-value fraud on a confirmed compromised card.
    """
    db.update_fraud_case(
        complaint_id,
        case_status="RESOLVED",
        resolution="Card permanently blocked; replacement card issued",
    )
    db.log_case_event(
        complaint_id,
        "CARD_PERMANENTLY_BLOCKED",
        "Card permanently blocked and replacement issued",
    )
    return {
        "action": "PERMANENTLY_BLOCK_CARD_AND_ISSUE_REPLACEMENT",
        "status": "CARD_BLOCKED_REPLACEMENT_ISSUED",
    }


def reject_fraud_claim(complaint_id, fraud_score):
    """BPMN task: 'Reject fraud'. Fires when score <= threshold."""
    db.update_fraud_case(
        complaint_id,
        case_status="CLOSED",
        resolution=f"Fraud claim rejected (score {fraud_score})",
    )
    db.log_case_event(
        complaint_id,
        "FRAUD_REJECTED",
        f"Fraud claim rejected - score {fraud_score} below threshold",
    )
    return {
        "action": "REJECT_FRAUD_CLAIM",
        "fraud_score": fraud_score,
        "status": "CLAIM_REJECTED",
    }


# ---------------------------------------------------------------------------
# Post-resolution: send final response to consumer and CFPB
# ---------------------------------------------------------------------------

def send_final_response(complaint_id, resolution_action, fraud_score):
    """
    BPMN Send Task: 'Send final response to consumer and CFPB'.
    Fires after every fraud investigation outcome (all four rules).
    """
    resolution_labels = {
        "AUTOMATIC_REFUND":
            "Your fraud claim has been approved and a refund has been issued.",
        "MANAGER_APPROVAL_AND_REFUND":
            "Your fraud claim has been approved. Your refund is pending "
            "manager authorisation and will be processed shortly.",
        "PERMANENTLY_BLOCK_CARD_AND_ISSUE_REPLACEMENT":
            "Your fraud claim has been approved. Your card has been "
            "permanently blocked and a replacement card has been issued.",
        "REJECT_FRAUD_CLAIM":
            "After investigation, we were unable to confirm fraudulent "
            "activity on your account. Your claim has been declined.",
    }

    resolution_text = resolution_labels.get(
        resolution_action,
        "Your fraud complaint has been reviewed and a decision has been made.",
    )

    subject = f"Decision on your fraud complaint - Case {complaint_id}"
    body = (
        f"Dear Customer,\n\n"
        f"We have completed our investigation of your fraud complaint "
        f"(ID: {complaint_id}).\n\n"
        f"{resolution_text}\n\n"
        f"If you have any questions, please contact us quoting your case ID.\n\n"
        f"This is an automated message from the Fraud Complaints System."
    )

    consumer_result = eu.send_notification_email(
        complaint_id=complaint_id,
        notification_type="FINAL_RESPONSE_CONSUMER",
        subject=subject,
        body=body,
        logical_recipient="consumer",
    )

    cfpb_body = (
        f"CFPB Case Update - Complaint {complaint_id}\n\n"
        f"Resolution: {resolution_action}\n"
        f"Fraud Score: {fraud_score}\n"
        f"Final response sent to consumer."
    )

    cfpb_result = eu.send_notification_email(
        complaint_id=complaint_id,
        notification_type="FINAL_RESPONSE_CFPB",
        subject=f"Complaint resolution - {complaint_id}",
        body=cfpb_body,
        logical_recipient="cfpb",
    )

    db.log_case_event(
        complaint_id,
        "FINAL_RESPONSE_SENT",
        f"Consumer: {consumer_result['status']}, "
        f"CFPB: {cfpb_result['status']}",
    )

    return {
        "complaint_id": str(complaint_id),
        "action": "SEND_FINAL_RESPONSE",
        "consumer_email": consumer_result,
        "cfpb_email": cfpb_result,
    }
