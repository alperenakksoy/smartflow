"""
run_batch_classification.py
============================
Runs the full classification + routing pipeline across the entire Already
Paid target dataset (240 rows) and writes a results CSV your professor can
actually inspect - this is the evidence that DT-1 and routing_table.py work
end-to-end on real data, not just on one hand-picked row.

FOLDER LAYOUT THIS EXPECTS (matches your actual project):
    smartflow-rpa/
        data/
            test_set_final.csv
        keywords/
            classify.py
            dt1_classifier.py
            run_batch_classification.py   <- this file
        resources/
            routing_table.py

Run from the project root:
    python keywords/run_batch_classification.py
"""

import sys
import os
import csv
import json

# ----------------------------------------------------------------
# Cross-folder import: routing_table.py lives in resources/, not
# keywords/, so it's not found automatically. Add resources/ to the
# import path before importing it.
# ----------------------------------------------------------------
THIS_DIR = os.path.dirname(os.path.abspath(__file__))          # .../keywords
PROJECT_ROOT = os.path.dirname(THIS_DIR)                        # .../smartflow-rpa
RESOURCES_DIR = os.path.join(PROJECT_ROOT, "resources")

sys.path.insert(0, THIS_DIR)          # so classify.py / dt1_classifier.py resolve
sys.path.insert(0, RESOURCES_DIR)     # so routing_table.py resolves

from classify import classify_complaint   # noqa: E402
from routing_table import route           # noqa: E402


def load_csv_rows(path):
    """Dependency-free CSV reader - no pandas needed for this script."""
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader)


def main():
    input_path = os.path.join(PROJECT_ROOT, "data", "test_set_final.csv")
    output_path = os.path.join(PROJECT_ROOT, "output", "batch_classification_results.csv")

    rows = load_csv_rows(input_path)
    print(f"Loaded {len(rows)} rows from {input_path}")

    results = []
    for row in rows:
        complaint_id = row.get("Complaint ID")
        consent = row.get("Consumer consent provided?", "") == "Consent provided"

        cls = classify_complaint(
            complaint_id=complaint_id,
            group_id=row.get("group_id"),
            issue=row.get("Issue"),
            sub_issue=row.get("Sub-issue"),
            narrative=row.get("Consumer complaint narrative"),
            company=row.get("Company"),
            state=row.get("State"),
            sub_product=row.get("Sub-product"),
            consent_provided=consent,
        )

        sub_type = cls["sub_type_confidence"]["assigned_sub_type"]
        confidence = cls["sub_type_confidence"]["confidence_score"]
        proceed = cls["routing_decision"]["proceed_to_rpa"]
        reason = cls["routing_decision"]["reason"]
        dept, priority = route(sub_type)

        results.append({
            "complaint_id": complaint_id,
            "group_id": row.get("group_id"),
            "assigned_sub_type": sub_type,
            "confidence_score": confidence,
            "proceed_to_rpa": proceed,
            "reason": reason,
            "department": dept,
            "priority": priority,
        })

    # ---- write results CSV ----
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    print(f"\nWrote {len(results)} results to {output_path}")

    # ---- summary ----
    from collections import Counter
    sub_type_counts = Counter(r["assigned_sub_type"] for r in results)
    dept_counts = Counter(r["department"] for r in results)
    proceed_count = sum(1 for r in results if r["proceed_to_rpa"])

    print("\n--- Sub-type distribution ---")
    for k, v in sub_type_counts.items():
        print(f"  {k}: {v}")

    print("\n--- Department routing ---")
    for k, v in dept_counts.items():
        print(f"  {k}: {v}")

    unclassified = dept_counts.get("UNCLASSIFIED_QUEUE", 0)
    missing_narrative_count = sum(1 for r in results if r["reason"] == "missing_narrative")
    consent_blocked_count = sum(1 for r in results if r["reason"] == "consent_not_provided")

    print(f"\nproceed_to_rpa = True: {proceed_count}/{len(results)}")
    print(f"UNCLASSIFIED_QUEUE: {unclassified}/{len(results)}")
    print(f"  - of which missing_narrative: {missing_narrative_count}")
    print(f"  - of which consent_not_provided: {consent_blocked_count}")
    print(f"  - of which other/unrecognized sub_type: {unclassified - missing_narrative_count - consent_blocked_count}")

    # Only warn if rows are unclassified for a reason OTHER than the expected
    # missing_narrative / consent_not_provided blocks - those are correct,
    # intentional behavior, not bugs. A genuine warning is an unrecognized
    # sub_type value reaching routing_table.py, which would indicate DT-1
    # returned something outside its 4 valid outputs.
    unexplained = unclassified - missing_narrative_count - consent_blocked_count
    if unexplained > 0:
        print(f"\n*** WARNING: {unexplained} rows hit UNCLASSIFIED_QUEUE for an unrecognized reason - check sub_type values ***")


if __name__ == "__main__":
    main()
