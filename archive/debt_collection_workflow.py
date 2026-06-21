def safe_text(value):
    return "" if value is None else str(value).lower()


def verify_debt_complaint(complaint_id, product, issue, narrative):
    if not complaint_id or not product or not issue:
        return "INCOMPLETE"

    if not narrative or str(narrative).strip() == "" or str(narrative).lower() == "nan":
        return "INCOMPLETE"

    return "VERIFIED"


def detect_debt_subtype(issue, sub_issue, narrative, original_issue=""):
    text = " ".join([
        safe_text(issue),
        safe_text(sub_issue),
        safe_text(narrative),
        safe_text(original_issue)
    ])

    if any(k in text for k in [
        "identity theft", "not mine", "not my account",
        "fraud", "opened without", "without my knowledge"
    ]):
        return "IDENTITY_THEFT"

    if any(k in text for k in [
        "debt not owed", "not owed", "not my debt",
        "attempts to collect debt not owed",
        "wrong amount", "do not owe"
    ]):
        return "DEBT_NOT_OWED"

    if any(k in text for k in [
        "paid", "already paid", "debt was paid",
        "paid in full", "settled"
    ]):
        return "ALREADY_PAID"

    if any(k in text for k in [
        "communication tactics", "harassment", "excessive calls",
        "profanity", "threatened", "abusive", "stop contacting",
        "do not call"
    ]):
        return "HARASSMENT"

    if any(k in text for k in [
        "false statements", "misrepresentation",
        "threatened legal action", "legal action"
    ]):
        return "FALSE_STATEMENTS"

    if any(k in text for k in [
        "written notification", "didn't receive enough information",
        "verify debt", "validation notice"
    ]):
        return "WRITTEN_NOTIFICATION"

    return "OTHER"


def detect_compliance_risk(subtype, narrative):
    text = safe_text(narrative)

    if subtype in ["HARASSMENT", "FALSE_STATEMENTS", "WRITTEN_NOTIFICATION"]:
        return "COMPLIANCE_RISK"

    if any(k in text for k in [
        "called before 8", "called after 9", "called my employer",
        "threatened", "profanity", "abusive", "stop contacting"
    ]):
        return "COMPLIANCE_RISK"

    return "NO_COMPLIANCE_RISK"


def calculate_debt_complexity(subtype, compliance_status):
    if subtype in ["IDENTITY_THEFT", "FALSE_STATEMENTS"]:
        return "HIGH"

    if compliance_status == "COMPLIANCE_RISK":
        return "HIGH"

    if subtype in ["DEBT_NOT_OWED", "ALREADY_PAID", "WRITTEN_NOTIFICATION"]:
        return "MEDIUM"

    return "LOW"


def route_debt_collection(subtype, complexity):
    if subtype == "IDENTITY_THEFT":
        return "FRAUD_UNIT", "HIGH", True, "SUSPEND_COLLECTION_AND_VERIFY_IDENTITY"

    if subtype == "HARASSMENT":
        return "COMPLIANCE_TEAM", "HIGH", True, "REVIEW_CALL_LOGS_AND_DNC_ESCALATION"

    if subtype == "FALSE_STATEMENTS":
        return "LEGAL_COMPLIANCE_DEPT", "HIGH", True, "LEGAL_COMPLIANCE_REVIEW"

    if subtype == "DEBT_NOT_OWED":
        return "DEBT_VALIDATION_DEPT", "STANDARD", False, "VALIDATE_DEBT_OWNERSHIP"

    if subtype == "ALREADY_PAID":
        return "DEBT_VALIDATION_DEPT", "STANDARD", False, "VERIFY_PAYMENT_HISTORY"

    if subtype == "WRITTEN_NOTIFICATION":
        return "DEBT_VALIDATION_DEPT", "STANDARD", False, "GENERATE_DEBT_VALIDATION_NOTICE"

    if complexity == "HIGH":
        return "HUMAN_REVIEW", "HIGH", True, "ESCALATE_TO_SPECIALIST"

    return "DEBT_COLLECTION_DEPT", "STANDARD", False, "STANDARD_DEBT_REVIEW"


def generate_debt_resolution(subtype):
    resolutions = {
        "IDENTITY_THEFT": "Collection activity suspended. Identity verification requested. Case routed to Fraud Unit.",
        "HARASSMENT": "Compliance review initiated. Call history and Do-Not-Call escalation triggered.",
        "FALSE_STATEMENTS": "Legal compliance review initiated due to possible false representation.",
        "DEBT_NOT_OWED": "Debt ownership validation initiated.",
        "ALREADY_PAID": "Payment history verification initiated.",
        "WRITTEN_NOTIFICATION": "Debt validation notice workflow initiated.",
        "OTHER": "Standard debt collection review initiated."
    }

    return resolutions.get(subtype, "Standard debt collection review initiated.")


def run_debt_collection_workflow(
    complaint_id,
    product,
    issue,
    sub_issue,
    narrative,
    confidence,
    original_issue=""
):
    account_status = verify_debt_complaint(
        complaint_id,
        product,
        issue,
        narrative
    )

    if account_status == "INCOMPLETE":
        return {
            "complaint_id": complaint_id,
            "department": "HUMAN_REVIEW",
            "priority": "HIGH",
            "human_review": True,
            "workflow_action": "REQUEST_MISSING_INFORMATION",
            "sub_type": "UNKNOWN",
            "complexity": "UNKNOWN",
            "resolution": "Missing required complaint information. Human review required."
        }

    if float(confidence) < 0.6:
        return {
            "complaint_id": complaint_id,
            "department": "HUMAN_REVIEW",
            "priority": "HIGH",
            "human_review": True,
            "workflow_action": "LOW_CONFIDENCE_ESCALATION",
            "sub_type": "UNKNOWN",
            "complexity": "UNKNOWN",
            "resolution": "Low confidence output. Complaint escalated to human specialist."
        }

    subtype = detect_debt_subtype(issue, sub_issue, narrative, original_issue)
    compliance_status = detect_compliance_risk(subtype, narrative)
    complexity = calculate_debt_complexity(subtype, compliance_status)

    department, priority, human_review, workflow_action = route_debt_collection(
        subtype,
        complexity
    )

    resolution = generate_debt_resolution(subtype)

    return {
        "complaint_id": complaint_id,
        "department": department,
        "priority": priority,
        "human_review": human_review,
        "workflow_action": workflow_action,
        "account_status": account_status,
        "sub_type": subtype,
        "compliance_status": compliance_status,
        "complexity": complexity,
        "resolution": resolution
    }