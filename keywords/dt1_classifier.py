"""
DT-1: Complaint Sub-Type Determination
=======================================
This is the decision table your professor reviewed and approved. It must be
the single source of truth for sub-type classification - routing_table.py
and classify.py both depend on this module rather than re-implementing the
logic or guessing from raw CFPB fields.

Inputs  (all derived from the CFPB complaint row, or from the LLM's read of
the narrative):
    issue                 - CFPB 'Issue' column value
    sub_issue             - CFPB 'Sub-issue' column value
    asserts_fraud         - bool, True if narrative asserts identity theft / fraud
    narrative_supports_claim - bool, True if the narrative text actually backs up
                               the Sub-issue label (see note below)

Output:
    one of: "Identity Theft", "Harassment", "Debt Not Owed", "Already Paid"

IMPORTANT - why narrative_supports_claim exists:
In the real dataset, 61 of 240 rows labelled Sub-issue == "Debt was paid" have
narratives that do NOT actually describe a payment (e.g. the complaint is
really about an FCRA disclosure dispute). DT-1 must not blindly trust the
Sub-issue label - if the narrative doesn't support it, route to
"Debt Not Owed (default)" / human review rather than confidently assigning
"Already Paid" on a label that doesn't match the evidence.
"""

from dataclasses import dataclass
from typing import Optional


VALID_SUBTYPES = (
    "Identity Theft",
    "Harassment",
    "Debt Not Owed",
    "Already Paid",
)

DEFAULT_SUBTYPE = "Debt Not Owed"  # DT-1's documented default branch


@dataclass
class DT1Input:
    issue: str
    sub_issue: Optional[str] = None
    asserts_fraud: bool = False
    narrative_supports_claim: bool = True


@dataclass
class DT1Result:
    sub_type: str
    rule_matched: str
    is_default: bool


# Issue-text fragments that indicate harassment / improper-contact behavior.
# Matched against CFPB 'Issue' values seen in the real dataset.
_HARASSMENT_ISSUE_FRAGMENTS = (
    "communication tactics",
    "threatened to contact",
    "false statements or representation",
    "improper contact",
)


def classify(dt1_input: DT1Input) -> DT1Result:
    """
    Evaluate DT-1 against a single complaint's fields.

    Rule order mirrors the approved decision table exactly:
      1. Attempts to collect debt not owed + fraud asserted        -> Identity Theft
      2. Attempts to collect debt not owed + debt not recognized   -> Debt Not Owed
      3. Communication tactics / threats / false statements        -> Harassment
      4. Written notification about debt + already paid (+ narrative supports it) -> Already Paid
      5. Anything else                                             -> Debt Not Owed (default)
    """
    issue = (dt1_input.issue or "").strip().lower()
    sub_issue = (dt1_input.sub_issue or "").strip().lower()

    # Rule 1: Identity Theft
    if "attempts to collect debt not owed" in issue and dt1_input.asserts_fraud:
        return DT1Result("Identity Theft", rule_matched="DT1-R1", is_default=False)

    # Rule 2: Debt Not Owed
    if "attempts to collect debt not owed" in issue and "debt not recognized" in sub_issue:
        return DT1Result("Debt Not Owed", rule_matched="DT1-R2", is_default=False)

    # Rule 3: Harassment
    if any(frag in issue for frag in _HARASSMENT_ISSUE_FRAGMENTS):
        return DT1Result("Harassment", rule_matched="DT1-R3", is_default=False)

    # Rule 4: Already Paid - only if the narrative actually supports the claim.
    # This is the guard against the 61/240 mislabeled rows found during data review.
    if "debt was paid" in sub_issue or "already paid" in sub_issue:
        if dt1_input.narrative_supports_claim:
            return DT1Result("Already Paid", rule_matched="DT1-R4", is_default=False)
        else:
            # Label says paid, narrative doesn't support it -> do not trust it blindly.
            return DT1Result(
                DEFAULT_SUBTYPE, rule_matched="DT1-R4-UNSUPPORTED", is_default=True
            )

    # Rule 5: Default
    return DT1Result(DEFAULT_SUBTYPE, rule_matched="DT1-DEFAULT", is_default=True)


def narrative_supports_payment_claim(narrative: str) -> bool:
    """
    Lightweight check used until the LLM-based check is wired in.
    The real pipeline should replace this with the LLM's
    payment_claim.claim_present field from the structured output schema -
    this function is a deterministic fallback / for unit tests.
    """
    if not narrative or not isinstance(narrative, str):
        return False
    text = narrative.lower()
    payment_words = ["paid", "payment", "pay it off", "paid in full", "paid off"]
    return any(w in text for w in payment_words)
