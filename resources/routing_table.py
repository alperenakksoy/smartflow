"""
routing_table.py
=================
Department/priority routing AFTER DT-1 sub-type classification.

Previous version keyed directly on raw CFPB (Product, Issue) pairs and
matched 0 of 240 rows in the Already Paid target dataset, because the
table's keys didn't reflect the actual CFPB schema (e.g. it expected an
Issue value of "Already paid", but that text only ever appears in the
Sub-issue column in the real data - never in Issue).

Fix: route on DT-1's OUTPUT (the four sub-types) instead of trying to
re-derive department/priority from raw CFPB text. classify.py now calls
dt1_classifier first; this table is the next step after that, not a
replacement for it.
"""

from typing import Tuple

# Keyed on DT-1's sub_type output - the only 4 valid keys.
SUBTYPE_ROUTING_TABLE = {
    "Identity Theft": ("FRAUD_UNIT", "HIGH"),
    "Harassment": ("COMPLIANCE_TEAM", "HIGH"),
    "Debt Not Owed": ("DEBT_VALIDATION_TEAM", "STANDARD"),
    "Already Paid": ("PAYMENT_VERIFICATION_TEAM", "STANDARD"),
}

DEFAULT_ROUTE = ("UNCLASSIFIED_QUEUE", "HUMAN_REVIEW")


def route(sub_type: str) -> Tuple[str, str]:
    """
    Look up (department, priority) for a DT-1 sub-type.
    Falls back to DEFAULT_ROUTE only for genuinely unrecognized sub_type
    values (e.g. malformed input) - NOT for normal default-branch
    complaints, which DT-1 already resolves to "Debt Not Owed".
    """
    return SUBTYPE_ROUTING_TABLE.get(sub_type, DEFAULT_ROUTE)


if __name__ == "__main__":
    # Smoke test against the real classify.py output for all 4 sub-types
    for st in ["Identity Theft", "Harassment", "Debt Not Owed", "Already Paid", "Unknown Type"]:
        dept, priority = route(st)
        print(f"{st:20s} -> department={dept:28s} priority={priority}")
