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
        resources/
            routing_table.py
        scripts/
            run_batch_classification.py   <- this file

Run from the project root:
    python scripts/run_batch_classification.py
"""

import sys
import os
import csv
import json

# ----------------------------------------------------------------
# Cross-folder import: classify.py / dt1_classifier.py live in
# keywords/, routing_table.py lives in resources/ - neither is found
# automatically from scripts/, so add both to the import path first.
# ----------------------------------------------------------------
THIS_DIR = os.path.dirname(os.path.abspath(__file__))          # .../scripts
PROJECT_ROOT = os.path.dirname(THIS_DIR)                        # .../smartflow-rpa
KEYWORDS_DIR = os.path.join(PROJECT_ROOT, "keywords")
RESOURCES_DIR = os.path.join(PROJECT_ROOT, "resources")

sys.path.insert(0, KEYWORDS_DIR)      # so classify.py / dt1_classifier.py resolve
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
        cls = classify_complaint(
            complaint_id=row["Complaint ID"],
            group_id=row.get("group_id"),
            issue=row["Issue"],
            sub_issue=row.get("Sub-issue"),
            narrative=row.get("Consumer complaint narrative"),
            company=row["Company"],
            state=row["State"],
            sub_product=row.get("Sub-product"),
            consent_provided=(row.get("Consumer consent provided?") == "Consent provided"),
        )

        department = route(cls["sub_type_confidence"]["assigned_sub_type"])

        results.append({
            "complaint_id": cls["complaint_id"],
            "assigned_sub_type": cls["sub_type_confidence"]["assigned_sub_type"],
            "confidence_score": cls["sub_type_confidence"]["confidence_score"],
            "proceed_to_rpa": cls["routing_decision"]["proceed_to_rpa"],
            "routing_reason": cls["routing_decision"]["reason"],
            "department": department,
        })

    os.makedirs(os.path.join(PROJECT_ROOT, "output"), exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    print(f"Wrote {len(results)} results to {output_path}")

    # ---- summary ----
    from collections import Counter
    sub_type_counts = Counter(r["assigned_sub_type"] for r in results)
    dept_counts = Counter(r["department"] for r in results)
    proceed_count = sum(1 for r in results if r["proceed_to_rpa"])

    print("--- Sub-type distribution ---")
    for k, v in sub_type_counts.items():
        print(f"  {k}: {v}")

    print("--- Department routing ---")
    for k, v in dept_counts.items():
        print(f"  {k}: {v}")

    print(f"proceed_to_rpa = True: {proceed_count}/{len(results)}")

    unclassified = [r for r in results if r["assigned_sub_type"] == "Unclassified"]
    if unclassified:
        print(f"UNCLASSIFIED_QUEUE: {len(unclassified)}/{len(results)}")
        missing_narrative = sum(1 for r in unclassified if r["routing_reason"] == "missing_narrative")
        no_consent = sum(1 for r in unclassified if r["routing_reason"] == "consent_not_provided")
        other = len(unclassified) - missing_narrative - no_consent
        print(f"  - of which missing_narrative: {missing_narrative}")
        print(f"  - of which consent_not_provided: {no_consent}")
        print(f"  - of which other/unrecognized sub_type: {other}")


if __name__ == "__main__":
    main()