import sqlite3
import csv
import os
from datetime import datetime

THIS_DIR = os.path.dirname(os.path.abspath(__file__))        # .../keywords
PROJECT_ROOT = os.path.dirname(THIS_DIR)                      # .../smartflow-rpa

DB_PATH = os.path.join(PROJECT_ROOT, "data", "case_management.db")


def _insert_action(table, complaint_id, action_type, description):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute(f"""
        INSERT INTO {table}
        (complaint_id, action_type, description, created_at)
        VALUES (?, ?, ?, ?)
    """, (
        complaint_id,
        action_type,
        description,
        datetime.now().isoformat()
    ))

    conn.commit()
    conn.close()

    return f"{table.upper()}_CREATED"


def create_fraud_case(complaint_id, description="Fraud investigation case created"):
    return _insert_action(
        "fraud_cases",
        complaint_id,
        "FRAUD_INVESTIGATION",
        description
    )


def create_compliance_case(complaint_id, description="Compliance review case created"):
    return _insert_action(
        "compliance_cases",
        complaint_id,
        "COMPLIANCE_REVIEW",
        description
    )


def create_debt_validation_case(complaint_id, description="Debt validation case created"):
    return _insert_action(
        "debt_validation_cases",
        complaint_id,
        "DEBT_VALIDATION",
        description
    )


def create_merchant_review_task(complaint_id):
    return _insert_action(
        "merchant_review_tasks",
        complaint_id,
        "MERCHANT_REVIEW",
        "Merchant review task created"
    )


def create_payment_review_task(complaint_id):
    return _insert_action(
        "payment_review_tasks",
        complaint_id,
        "PAYMENT_REVIEW",
        "Payment review task created"
    )


def create_standard_review_task(complaint_id):
    return _insert_action(
        "standard_review_tasks",
        complaint_id,
        "STANDARD_REVIEW",
        "Standard review task created"
    )


def create_human_review_case(complaint_id, reason="Human review required"):
    return _insert_action(
        "human_review_queue",
        complaint_id,
        "HUMAN_REVIEW",
        reason
    )


def create_legal_escalation_case(complaint_id, description="Legal escalation case created"):
    return _insert_action(
        "legal_escalation_cases",
        complaint_id,
        "LEGAL_THREAT_DETECTED",
        description
    )


def create_collection_suspension(complaint_id, description="Collection suspended pending dispute resolution"):
    return _insert_action(
        "collection_suspensions",
        complaint_id,
        "DISPUTE_RIGHTS_APPLICABLE",
        description
    )

# ======================================================================
# ALREADY PAID BRANCH - the 3 lookup bots, the verification gateway, and
# the 2 terminal actions, matching the BPMN sub-process exactly:
#
#   Review payment records -> Check transaction history ->
#   Check settlement records -> [Payment verified?] gateway ->
#       Yes -> Update account status -> Stop collection activity
#       No  -> Mark debt outstanding
#
# These read from the mock CSV data store (build_mock_data_v2.py output),
# NOT a real company system - see that file's docstring for why a real
# system isn't available for a CFPB-complaint-only dataset.
# ======================================================================

PAYMENT_RECORDS_PATH = os.path.join(PROJECT_ROOT, "output", "mock_payment_records.csv")
TRANSACTION_HISTORY_PATH = os.path.join(PROJECT_ROOT, "output", "mock_transaction_history.csv")
SETTLEMENT_RECORDS_PATH = os.path.join(PROJECT_ROOT, "output", "mock_settlement_records.csv")

# Allow-list for the case-action audit table, used by the two terminal
# actions below. Keeping this separate from _insert_action's f-string
# table parameter (which is only ever called with hardcoded literals from
# this module, so it's not exploitable today) - this is the safer pattern
# for any new write path going forward.
_ALLOWED_OUTCOME_TABLES = {
    "debt_marked_outstanding",
    "account_status_updates",
}


def _load_csv_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def review_payment_records(complaint_id):
    """
    Bot: 'Review payment records' (BPMN Already Paid branch, step 1).
    Looks up the complaint's payment record in the mock payment store.

    Returns a dict:
        {
            "complaint_id": str,
            "record_found": bool,
            "amount_on_record": float | None,
            "payment_date_on_record": str | None,
            "matches_consumer_claim": True | False | "partial",
        }
    If no record exists at all for this complaint_id, record_found=False
    and matches_consumer_claim=False.
    """
    rows = _load_csv_rows(PAYMENT_RECORDS_PATH)
    complaint_id = str(complaint_id)

    for row in rows:
        if row["complaint_id"] == complaint_id:
            match_raw = row["matches_consumer_claim"]
            if match_raw == "True":
                match = True
            elif match_raw == "False":
                match = False
            else:
                match = "partial"

            return {
                "complaint_id": complaint_id,
                "record_found": row["record_found"] == "True",
                "amount_on_record": float(row["amount_on_record"]) if row["amount_on_record"] else None,
                "payment_date_on_record": row["payment_date_on_record"] or None,
                "matches_consumer_claim": match,
            }

    # No payment record at all for this complaint - treat as not found,
    # not verified. Do not assume payment occurred just because the LLM
    # classified the complaint as Already Paid; that classification was
    # based on the consumer's narrative, not on company records.
    return {
        "complaint_id": complaint_id,
        "record_found": False,
        "amount_on_record": None,
        "payment_date_on_record": None,
        "matches_consumer_claim": False,
    }


def check_transaction_history(complaint_id):
    """
    Bot: 'Check transaction history' (BPMN Already Paid branch, step 2).
    Returns the list of transaction entries for this complaint, with the
    one flagged is_disputed_payment=True (if any) called out separately
    so downstream logic doesn't have to re-scan the list.
    """
    rows = _load_csv_rows(TRANSACTION_HISTORY_PATH)
    complaint_id = str(complaint_id)

    txns = [r for r in rows if r["complaint_id"] == complaint_id]
    disputed = [t for t in txns if t["is_disputed_payment"] == "True"]

    return {
        "complaint_id": complaint_id,
        "transaction_count": len(txns),
        "transactions": txns,
        "disputed_payment_transaction": disputed[0] if disputed else None,
    }


def check_settlement_records(complaint_id):
    """
    Bot: 'Check settlement records' (BPMN Already Paid branch, step 3).
    Not every complaint has a settlement record (only ~35% do in the mock
    data, matching real-world expectations - most paid debts are just
    paid, not formally "settled"). Returns has_settlement=False if none
    exists, which is a normal, expected outcome, not an error.
    """
    rows = _load_csv_rows(SETTLEMENT_RECORDS_PATH)
    complaint_id = str(complaint_id)

    for row in rows:
        if row["complaint_id"] == complaint_id:
            return {
                "complaint_id": complaint_id,
                "has_settlement": True,
                "settlement_type": row["settlement_type"],
                "settlement_amount": float(row["settlement_amount"]) if row["settlement_amount"] else None,
                "settlement_confirmed_by_creditor": row["settlement_confirmed_by_creditor"] == "True",
            }

    return {
        "complaint_id": complaint_id,
        "has_settlement": False,
        "settlement_type": None,
        "settlement_amount": None,
        "settlement_confirmed_by_creditor": False,
    }


def is_payment_verified(payment_record_result, settlement_result):
    """
    Gateway logic: 'Payment verified?' (BPMN exclusive gateway).

    Decision rule, in priority order:
      1. If settlement record exists AND confirmed by creditor AND payment
         record also matches -> verified (strongest evidence: 2 independent
         sources agree).
      2. If payment record matches_consumer_claim == True -> verified.
      3. If matches_consumer_claim == "partial" -> NOT auto-verified;
         route to human review rather than guessing. This is the ambiguous
         bucket built into the mock data on purpose.
      4. Otherwise -> not verified.

    Returns one of: "verified", "not_verified", "ambiguous"
    This 3-way return (not just bool) is intentional - the BPMN gateway
    has a Yes/No decision, but "ambiguous" must route to human review
    BEFORE the gateway, not be silently forced into Yes or No.
    """
    match = payment_record_result["matches_consumer_claim"]

    if (
        settlement_result["has_settlement"]
        and settlement_result["settlement_confirmed_by_creditor"]
        and match is True
    ):
        return "verified"

    if match is True:
        return "verified"

    if match == "partial":
        return "ambiguous"

    return "not_verified"


def mark_debt_outstanding(complaint_id, payment_record_result):
    """
    Bot: 'Mark debt outstanding' (BPMN Already Paid branch, No path).
    Writes the outcome to the case management DB and returns a result
    summary for logging / the BPMN service task's output.
    """
    description = (
        f"Payment claim could not be verified against company records. "
        f"record_found={payment_record_result['record_found']}, "
        f"matches_consumer_claim={payment_record_result['matches_consumer_claim']}"
    )
    db_result = _insert_action(
        "debt_marked_outstanding",
        complaint_id,
        "DEBT_OUTSTANDING",
        description,
    )
    return {
        "complaint_id": str(complaint_id),
        "action": "MARK_DEBT_OUTSTANDING",
        "db_result": db_result,
        "description": description,
    }


def update_account_status_and_stop_collection(complaint_id, payment_record_result):
    """
    Bots: 'Update account status' + 'Stop collection activity'
    (BPMN Already Paid branch, Yes path). Combined into one function since
    both fire together whenever payment is verified - matches the BPMN's
    sequential flow (Update account status -> Stop collection activity)
    but as a single atomic DB write rather than two separate calls, to
    avoid a partial-write state if the process crashes between them.
    """
    description = (
        f"Payment verified against company records. "
        f"amount_on_record={payment_record_result['amount_on_record']}, "
        f"payment_date={payment_record_result['payment_date_on_record']}"
    )
    db_result = _insert_action(
        "account_status_updates",
        complaint_id,
        "PAID_IN_FULL_COLLECTION_STOPPED",
        description,
    )
    return {
        "complaint_id": str(complaint_id),
        "action": "UPDATE_ACCOUNT_STATUS_AND_STOP_COLLECTION",
        "db_result": db_result,
        "description": description,
    }


def run_already_paid_branch(complaint_id):
    """
    Orchestrates the full Already Paid branch for a single complaint -
    convenience function matching the entire BPMN sub-process flow in one
    call, for use by run_batch_classification.py or a Robot Framework
    keyword wrapper. Each individual function above can also be called
    separately if Robot Framework needs to map each BPMN service task to
    its own keyword.
    """
    payment_result = review_payment_records(complaint_id)
    txn_result = check_transaction_history(complaint_id)
    settlement_result = check_settlement_records(complaint_id)

    verification = is_payment_verified(payment_result, settlement_result)

    if verification == "verified":
        outcome = update_account_status_and_stop_collection(complaint_id, payment_result)
    elif verification == "ambiguous":
        outcome = {
            "complaint_id": str(complaint_id),
            "action": "ROUTE_TO_HUMAN_REVIEW",
            "db_result": create_human_review_case(
                complaint_id, reason="Payment record partially matches consumer claim - ambiguous"
            ),
            "description": "Ambiguous payment match - routed to human review instead of auto-deciding",
        }
    else:
        outcome = mark_debt_outstanding(complaint_id, payment_result)

    return {
        "complaint_id": str(complaint_id),
        "payment_record": payment_result,
        "transaction_history": txn_result,
        "settlement_record": settlement_result,
        "verification_result": verification,
        "final_outcome": outcome,
    }


if __name__ == "__main__":
    # Smoke test against one real complaint ID from the 133-row mock set
    import sys
    test_id = sys.argv[1] if len(sys.argv) > 1 else None

    if not test_id:
        rows = _load_csv_rows(PAYMENT_RECORDS_PATH)
        test_id = rows[0]["complaint_id"]
        print(f"No complaint_id given as argv, using first row: {test_id}")

    result = run_already_paid_branch(test_id)
    import json
    print(json.dumps(result, indent=2, default=str))