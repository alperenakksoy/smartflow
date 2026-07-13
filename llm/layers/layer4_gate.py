from __future__ import annotations
import re
from config import (
    PRODUCT_WEIGHT,
    ISSUE_WEIGHT,
    NER_WEIGHT,
    AUTO_PROCESS_THRESHOLD,
    HUMAN_REVIEW_THRESHOLD,
)


def is_generic_template_dispute(narrative: str) -> bool:
    """Detect copy-paste boilerplate credit report / FCRA dispute templates."""
    if not narrative:
        return False
    text = narrative.lower()

    # 1. Direct references to credit reporting laws
    law_patterns = [
        r"15\s*u\.?s\.?c\.?\s*1681",
        r"fcra",
        r"fair\s+credit\s+reporting\s+act",
        r"gramm\s*-\s*leach\s*-\s*bliley",
        r"glba",
        r"15\s*u\.?s\.?c\.?\s*680[1-9]",
        r"15\s*u\.?s\.?c\.?\s*1692g",
        r"usc\s*1681[ei]",
        r"usc\s*1681s",
    ]

    # 2. Key phrases used in boilerplates
    boilerplate_phrases = [
        "there are collection accounts on my report",
        "entitled to an accurate credit report",
        "remove all inaccurate items",
        "request a review of these entries",
        "delete this account",
        "unauthorized accounts and transactions that have appeared on my credit report",
        "discrepancies and inaccuracies that suggest a case of identity theft",
        "i have the right to make sure my private information isn't shared",
        "furnisher of information to credit agencies",
        "maintain reasonable procedures designed to avoid violations",
        "withhold my consent for electronic communication",
        "information relates to a consumer to any consumer reporting agency",
        "notice to agent is notice to principal",
        "nonpublic personal information",
        "revoking any and all authorization",
        "under risk of legal consequences",
    ]

    has_law = any(re.search(pat, text) for pat in law_patterns)
    has_boilerplate = any(phrase in text for phrase in boilerplate_phrases)

    if has_law:
        action_keywords = ["delete", "remove", "discrepancies", "inaccurate", "credit report", "credit file", "credit bureau", "furnish", "dispute", "investigate"]
        if any(keyword in text for keyword in action_keywords):
            return True

    if has_boilerplate:
        return True

    return False


def confidence_gate(
    product_conf: float,
    issue_conf: float,
    ner_conf: float = 0.0,
    priority: str = "STANDARD",
    compliance_flags: list | None = None,
    narrative: str | None = None,
) -> dict:
    if compliance_flags is None:
        compliance_flags = []
    else:
        compliance_flags = list(compliance_flags)

    # Detect template dispute and escalate priority
    if narrative and is_generic_template_dispute(narrative):
        priority = "HIGH"
        if "GENERIC_TEMPLATE_DISPUTE" not in compliance_flags:
            compliance_flags.append("GENERIC_TEMPLATE_DISPUTE")

    combined = round(
        (product_conf * PRODUCT_WEIGHT)
        + (issue_conf   * ISSUE_WEIGHT)
        + (ner_conf     * NER_WEIGHT),
        4,
    )

    if combined >= AUTO_PROCESS_THRESHOLD:
        decision = "AUTO_PROCESS"
    elif combined >= HUMAN_REVIEW_THRESHOLD:
        decision = "HUMAN_REVIEW"
    else:
        decision = "UNCLASSIFIED"

    # Enforce strict gating rules for AUTO_PROCESS
    if decision == "AUTO_PROCESS":
        if product_conf < 0.90 or issue_conf < 0.85 or ner_conf < 0.50:
            decision = "HUMAN_REVIEW"

    # HIGH priority cannot be auto-processed — escalate to human review
    if priority == "HIGH" and decision == "AUTO_PROCESS":
        decision = "HUMAN_REVIEW"

    flags_str = ", ".join(compliance_flags) if compliance_flags else "none"
    reason = (
        f"combined={combined:.3f} "
        f"(prod={product_conf:.2f}×{PRODUCT_WEIGHT}, "
        f"issue={issue_conf:.2f}×{ISSUE_WEIGHT}, "
        f"ner={ner_conf:.2f}×{NER_WEIGHT}); "
        f"priority={priority}; flags=[{flags_str}]"
    )

    return {
        "combined_confidence": combined,
        "decision":            decision,
        "decision_reason":     reason,
    }
