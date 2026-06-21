def run_credit_card_workflow(complaint_id, product, issue, narrative, confidence):
    text = f"{issue} {narrative}".lower()

    if not complaint_id or not product or not issue or not narrative:
        return {
            "department": "HUMAN_REVIEW",
            "priority": "HIGH",
            "human_review": True,
            "workflow_action": "REQUEST_MISSING_INFORMATION",
            "resolution": "Missing required information."
        }

    if float(confidence) < 0.6:
        return {
            "department": "HUMAN_REVIEW",
            "priority": "HIGH",
            "human_review": True,
            "workflow_action": "LOW_CONFIDENCE_ESCALATION",
            "resolution": "Low confidence. Human review required."
        }

    if any(k in text for k in ["fraud", "unauthorized", "not made by me", "not me", "stolen"]):
        return {
            "department": "FRAUD_UNIT",
            "priority": "HIGH",
            "human_review": True,
            "workflow_action": "BLOCK_CARD_AND_INVESTIGATE",
            "resolution": "Fraud investigation case created. Temporary card block recommended."
        }

    if any(k in text for k in ["billing", "dispute", "overcharged", "wrong amount"]):
        return {
            "department": "BILLING_DEPT",
            "priority": "STANDARD",
            "human_review": False,
            "workflow_action": "REVIEW_TRANSACTION_HISTORY",
            "resolution": "Billing dispute review initiated."
        }

    if any(k in text for k in ["payment", "late fee", "autopay", "auto-pay"]):
        return {
            "department": "PAYMENT_REVIEW_DEPT",
            "priority": "STANDARD",
            "human_review": False,
            "workflow_action": "CHECK_PAYMENT_RECORDS",
            "resolution": "Payment review initiated."
        }

    return {
        "department": "CREDIT_CARD_SUPPORT",
        "priority": "STANDARD",
        "human_review": False,
        "workflow_action": "STANDARD_CREDIT_CARD_REVIEW",
        "resolution": "Standard credit card review initiated."
    }