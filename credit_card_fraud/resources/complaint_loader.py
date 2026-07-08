"""
complaint_loader.py
====================
Loads complaints from group_A.csv, filters for Credit card product
complaints only, and prepares them as input for the fraud workflow.

Debt collection complaints are skipped - they belong to the debt
collection workflow, not this one.
"""

import csv
import os

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(THIS_DIR)
CSV_PATH = os.path.join(PROJECT_ROOT, "data", "group_A.csv")


def load_credit_card_complaints(csv_path=None, limit=None):
    """
    Reads group_A.csv and returns only Credit card complaints,
    formatted as dicts ready for the fraud workflow.

    Args:
        csv_path: optional override path to the CSV file
        limit:    optional maximum number of complaints to return
                  (useful for demos - e.g. limit=1 processes one case)

    Returns:
        list of dicts, each ready to feed into route_complaint()
    """
    path = csv_path or CSV_PATH
    complaints = []

    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            product = (row.get("Product") or "").strip()

            # Filter: only Credit card complaints enter this workflow.
            # Debt collection goes to the debt collection workflow.
            if product.lower() != "credit card":
                continue

            complaint_id = (row.get("Complaint ID") or "").strip()

            complaints.append({
                "complaint_id":   complaint_id,
                "consumer_id":    f"CUST_{complaint_id}",
                "narrative":      (row.get("Consumer complaint narrative") or "").strip(),
                "complaint_type": (row.get("Issue") or "").strip(),
                "product":        product,
                "company":        (row.get("Company") or "").strip(),
                "state":          (row.get("State") or "").strip(),
                "date_received":  (row.get("Date received") or "").strip(),
            })

            if limit and len(complaints) >= limit:
                break

    return complaints


def print_summary(csv_path=None):
    """Prints a summary: total rows, credit card count, debt collection count."""
    path = csv_path or CSV_PATH
    total = 0
    credit_card = 0
    debt_collection = 0
    other = 0

    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            total += 1
            product = (row.get("Product") or "").strip().lower()
            if product == "credit card":
                credit_card += 1
            elif product == "debt collection":
                debt_collection += 1
            else:
                other += 1

    print(f"Total complaints in file:   {total}")
    print(f"Credit card (this workflow): {credit_card}")
    print(f"Debt collection (skipped):   {debt_collection}")
    print(f"Other products (skipped):    {other}")


if __name__ == "__main__":
    print_summary()
    print()
    complaints = load_credit_card_complaints(limit=3)
    print(f"First {len(complaints)} credit card complaints loaded:")
    for c in complaints:
        print(f"  - {c['complaint_id']}: {c['complaint_type'][:60]}")