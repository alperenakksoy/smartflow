"""
extract_already_paid_source.py
================================
Step 2 of the pipeline setup. Takes the output of
run_batch_classification.py (output/batch_classification_results.csv) and
extracts the full source rows for every complaint that was classified as
Already Paid with proceed_to_rpa=True, pulling the original CFPB columns
(Company, narrative, etc.) back from data/test_set_final.csv.

Produces: output/already_paid_133_source.csv
This is the file build_mock_data_v2.py reads to generate the mock
payment/transaction/settlement data.

RUN ORDER (from project root):
    1. python keywords/run_batch_classification.py
    2. python keywords/extract_already_paid_source.py     <- this file
    3. python keywords/build_mock_data_v2.py
    4. python -m robot --outputdir tests/results tests/already_paid_pipeline.robot
"""

import csv
import os

THIS_DIR = os.path.dirname(os.path.abspath(__file__))       # .../keywords
PROJECT_ROOT = os.path.dirname(THIS_DIR)                     # .../smartflow-rpa

RESULTS_PATH = os.path.join(PROJECT_ROOT, "output", "batch_classification_results.csv")
SOURCE_DATA_PATH = os.path.join(PROJECT_ROOT, "data", "test_set_final.csv")
OUTPUT_PATH = os.path.join(PROJECT_ROOT, "output", "already_paid_133_source.csv")


def main():
    if not os.path.exists(RESULTS_PATH):
        raise FileNotFoundError(
            f"{RESULTS_PATH} not found. Run keywords/run_batch_classification.py first."
        )
    if not os.path.exists(SOURCE_DATA_PATH):
        raise FileNotFoundError(
            f"{SOURCE_DATA_PATH} not found. Check your data/ folder."
        )

    with open(RESULTS_PATH, newline="", encoding="utf-8") as f:
        results = list(csv.DictReader(f))

    already_paid_ids = {
        r["complaint_id"] for r in results
        if r["assigned_sub_type"] == "Already Paid" and r["proceed_to_rpa"] == "True"
    }
    print(f"Found {len(already_paid_ids)} complaint IDs classified as "
          f"Already Paid with proceed_to_rpa=True")

    with open(SOURCE_DATA_PATH, newline="", encoding="utf-8") as f:
        source_rows = list(csv.DictReader(f))

    matched = [r for r in source_rows if r["Complaint ID"] in already_paid_ids]
    print(f"Matched {len(matched)} full source rows from {SOURCE_DATA_PATH}")

    if len(matched) != len(already_paid_ids):
        print(
            f"*** WARNING: expected {len(already_paid_ids)} matches but got "
            f"{len(matched)} - some complaint IDs from the results file were "
            f"not found in the source data. Check for ID format mismatches. ***"
        )

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as f:
        if matched:
            writer = csv.DictWriter(f, fieldnames=list(matched[0].keys()))
            writer.writeheader()
            writer.writerows(matched)

    print(f"\nWrote {len(matched)} rows to {OUTPUT_PATH}")
    print("Next step: python keywords/build_mock_data_v2.py")


if __name__ == "__main__":
    main()
