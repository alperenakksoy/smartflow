import json
from typing import Optional, List

from pydantic import BaseModel

from utils.ollama_client import get_llm
from utils.prompts import LAYER3_EXTRACTION_PROMPT


class DebtNER(BaseModel):
    amount:               Optional[str]       = None
    debt_status:          Optional[str]       = None  # already_paid | not_paid | unknown
    workplace_contact:    Optional[bool]      = None
    legal_threat:         Optional[bool]      = None
    dates:                Optional[List[str]] = None
    creditor_name:        Optional[str]       = None
    dispute_raised:       Optional[bool]      = None
    communication_channel: Optional[str]     = None  # phone | mail | in_person | unknown


_FALLBACK = DebtNER(
    amount=None,
    debt_status="unknown",
    workplace_contact=False,
    legal_threat=False,
    dates=[],
    creditor_name=None,
    dispute_raised=False,
    communication_channel="unknown",
)


def extract_entities(narrative: str, max_retries: int = 2) -> tuple[DebtNER, float]:
    llm = get_llm()
    try:
        structured_llm = llm.with_structured_output(DebtNER)
        prompt = LAYER3_EXTRACTION_PROMPT.format(narrative=narrative)
        ner = structured_llm.invoke(prompt)
        if ner is None:
            return _FALLBACK, 0.0
        ner_confidence = _score_ner_quality(ner)
        return ner, ner_confidence
    except Exception:
        return _FALLBACK, 0.0


def _score_ner_quality(ner: DebtNER) -> float:
    """Extraction completeness score: counts how many of the 8 entities were resolved.

    Rationale: fewer extractable entities → more ambiguous complaint → lower routing
    confidence. Does not require an extra LLM call and avoids the verification self-doubt
    anti-pattern. Validated via ground truth annotation (evaluation/ner_evaluation.py).
    """
    score = 0.0
    if ner.amount is not None:                              score += 0.15
    if ner.debt_status not in (None, "unknown"):            score += 0.15
    if ner.workplace_contact is not None:                   score += 0.10
    if ner.legal_threat is not None:                        score += 0.10
    if ner.creditor_name is not None:                       score += 0.15
    if ner.dispute_raised is not None:                      score += 0.10
    if ner.communication_channel not in (None, "unknown"):  score += 0.10
    if ner.dates:                                           score += 0.10
    return round(max(0.35, min(0.95, score)), 4)


def apply_compliance_rules(ner: DebtNER) -> dict:
    priority = "STANDARD"
    flags    = []

    if ner.workplace_contact:
        priority = "HIGH"
        flags.append("FDCPA_WORKPLACE_CONTACT")

    if ner.legal_threat:
        priority = "HIGH"
        flags.append("LEGAL_THREAT_DETECTED")

    if ner.debt_status == "already_paid":
        flags.append("VALIDATE_PAYMENT_RECORDS")

    if ner.dispute_raised:
        flags.append("DISPUTE_RIGHTS_APPLICABLE")

    return {"priority": priority, "compliance_flags": flags}
