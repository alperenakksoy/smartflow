"""
transaction_actions.py
=======================
Implements DT-03 Disputed Transactions Retrieval Sub-Process actions.
Controls retrieval of disputed transaction data within the 14-day window.

DT-03 rules covered here (hit policy: UNIQUE):
    Rule 1: info received + transactions provided  -> Retrieve disputed
                                                      transactions, proceed
    Rule 2: info received + transactions missing   -> Re-request transaction
                                                      info (BPMN Send Task)
    Rule 3: info not received + 14-day timer       -> Generate closure notice
    Rule 4: info not received + timer not reached  -> Wait (timer continues)
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import email_utils as eu
import db_utils as db


def check_disputed_transactions(transaction_info):
    """
    Checks whether disputed transaction data has been provided.

    Args:
        transaction_info: dict with keys:
            transactions_provided (bool),
            transactions (list of dicts, each with date, merchant,
            amount, currency)

    Returns:
        dict with keys: provided (bool), transactions (list)
    """
    provided = (
        transaction_info.get("transactions_provided", False)
        and len(transaction_info.get("transactions", [])) > 0
    )
    return {
        "provided": provided,
        "transactions": transaction_info.get("transactions", []),
    }


def retrieve_disputed_transactions(complaint_id, transaction_info):
    """
    Implements DT-03 Disputed Transactions Retrieval (hit policy: UNIQUE).

    Args:
        complaint_id:      the fraud case ID
        transaction_info:  dict with keys transactions_provided (bool)
                           and transactions (list)

    Returns:
        dict with keys: retrieval_result, next_action, transactions
    """
    check = check_disputed_transactions(transaction_info)

    if not check["provided"]:
        db.log_case_event(
            complaint_id,
            "DISPUTED_TRANSACTIONS_MISSING",
            "No disputed transactions provided by consumer",
        )
        return {
            "retrieval_result": "Not Provided",
            "next_action": "REQUEST_TRANSACTION_INFORMATION",
            "transactions": [],
        }

    db.log_case_event(
        complaint_id,
        "DISPUTED_TRANSACTIONS_RETRIEVED",
        f"{len(check['transactions'])} disputed transaction(s) retrieved",
    )
    return {
        "retrieval_result": "Retrieved",
        "next_action": "PROCEED_TO_FRAUD_INVESTIGATION",
        "transactions": check["transactions"],
    }


def request_transaction_information(complaint_id):
    """
    BPMN Send Task: 'Request transaction information'.
    Fires when DT-03 Rule 2 determines no transactions were provided.
    Sends a real email to the test mailbox.
    """
    subject = f"Disputed transaction details required - Case {complaint_id}"
    body = (
        f"We are processing your fraud complaint (ID: {complaint_id}) "
        f"and require the details of the disputed transactions.\n\n"
        f"Please provide:\n"
        f"  - Transaction date(s)\n"
        f"  - Merchant name(s)\n"
        f"  - Transaction amount(s)\n"
        f"  - Any supporting documentation (receipts, statements)\n\n"
        f"Please reply within 14 days. If we do not receive this "
        f"information in time, your case will be closed.\n\n"
        f"This is an automated message from the Fraud Complaints System."
    )

    send_result = eu.send_notification_email(
        complaint_id=complaint_id,
        notification_type="REQUEST_TRANSACTION_INFORMATION",
        subject=subject,
        body=body,
        logical_recipient="consumer",
    )

    db.log_case_event(
        complaint_id,
        "REQUEST_TRANSACTION_INFORMATION_SENT",
        f"Email status: {send_result['status']}",
    )

    return {
        "complaint_id": str(complaint_id),
        "action": "REQUEST_TRANSACTION_INFORMATION",
        "email_result": send_result,
    }
