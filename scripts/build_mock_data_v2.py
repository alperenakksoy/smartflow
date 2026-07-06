"""
build_mock_data_v2.py
======================
Regenerates the mock company-side data store against the REAL 74 complaint
IDs that came out of the actual classify.py + DT-1 run on group_A.csv (the
2,000-row group your CSV poller actually pulls from), not the earlier
240-row curated test_set_final.csv (which produces a different 133-row
Already Paid set the live pipeline does not use).

Why regenerate rather than reuse the old files:
The original mock_payment_records.csv etc. were built against a hand-picked
Already Paid subset that didn't correspond to group_A.csv at all. Reusing
those files meant Complaint IDs from the CSV poller's actual input
(group_A.csv) never matched anything in the mock data, so payment
verification always returned not_verified regardless of ground truth.

No pandas dependency - matches classify.py / run_batch_classification.py.

Source file expected (output of classify.py's DT-1 run against group_A.csv,
filtered to assigned_sub_type == "Already Paid"):
    output/already_paid_74_source_groupA.csv

Outputs (written to output/):
    mock_payment_records.csv
    mock_transaction_history.csv
    mock_settlement_records.csv
    gateway_verification_summary.csv
"""

import csv
import os
import random
import re
from datetime import datetime, timedelta

random.seed(42)

THIS_DIR = os.path.dirname(os.path.abspath(__file__))        # .../keywords
PROJECT_ROOT = os.path.dirname(THIS_DIR)                      # .../smartflow-rpa

SOURCE_PATH = os.path.join(PROJECT_ROOT, "output", "already_paid_74_source_groupA.csv")

PAYMENT_METHODS = ["bank_transfer", "credit_card", "check", "cash", "auto_pay"]


def narrative_supports_payment(text: str) -> bool:
    text = (text or "").lower()
    return any(w in text for w in ["paid", "payment", "pay it off", "paid in full", "paid off"])


def random_date_within(start_days_ago: int, end_days_ago: int) -> str:
    days = random.randint(end_days_ago, start_days_ago)
    return (datetime.today() - timedelta(days=days)).strftime("%Y-%m-%d")


def extract_dollar_amount(text: str):
    matches = re.findall(r"\{\$([0-9,]+\.\d{2})\}", text or "")
    if matches:
        try:
            return float(matches[0].replace(",", ""))
        except ValueError:
            return None
    return None


def load_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    rows = load_rows(SOURCE_PATH)
    print(f"Loaded {len(rows)} real classified Already Paid complaints (group_A)")

    payment_records = []
    transaction_history = []
    settlement_records = []

    for row in rows:
        cid = row["Complaint ID"]
        company = row["Company"]
        narrative = row["Consumer complaint narrative"]
        supports = narrative_supports_payment(narrative)  # True for all rows by construction
        claimed_amount = extract_dollar_amount(narrative)
        amount = claimed_amount if claimed_amount else round(random.uniform(50, 3000), 2)
        pay_date = random_date_within(900, 30)

        # All rows already passed the LLM confidence + narrative check via
        # DT-1, so weight outcomes more heavily toward verified - but still
        # keep a real mix so the "No" and "Ambiguous" gateway paths get
        # exercised too.
        outcome = random.choices(
            ["verified", "not_verified", "ambiguous"],
            weights=[0.70, 0.15, 0.15],
        )[0]

        if outcome == "verified":
            payment_records.append({
                "complaint_id": cid, "company": company, "record_found": True,
                "amount_on_record": amount, "payment_date_on_record": pay_date,
                "payment_method": random.choice(PAYMENT_METHODS),
                "matches_consumer_claim": True,
            })
        elif outcome == "not_verified":
            if random.random() < 0.5:
                payment_records.append({
                    "complaint_id": cid, "company": company, "record_found": False,
                    "amount_on_record": "", "payment_date_on_record": "",
                    "payment_method": "", "matches_consumer_claim": False,
                })
            else:
                wrong_amount = round(amount * random.uniform(0.3, 0.7), 2)
                payment_records.append({
                    "complaint_id": cid, "company": company, "record_found": True,
                    "amount_on_record": wrong_amount, "payment_date_on_record": pay_date,
                    "payment_method": random.choice(PAYMENT_METHODS),
                    "matches_consumer_claim": False,
                })
        else:  # ambiguous
            partial_amount = round(amount * random.uniform(0.85, 0.99), 2)
            payment_records.append({
                "complaint_id": cid, "company": company, "record_found": True,
                "amount_on_record": partial_amount, "payment_date_on_record": pay_date,
                "payment_method": random.choice(PAYMENT_METHODS),
                "matches_consumer_claim": "partial",
            })

        # transaction history: 1-3 entries
        n_txns = random.randint(1, 3)
        for i in range(n_txns):
            is_relevant = (outcome == "verified" and i == 0)
            transaction_history.append({
                "complaint_id": cid, "company": company,
                "transaction_id": f"TXN-{cid}-{i+1}",
                "transaction_date": random_date_within(900, 30),
                "transaction_amount": amount if is_relevant else round(random.uniform(10, 500), 2),
                "transaction_type": "payment" if is_relevant else random.choice(
                    ["fee", "interest_charge", "payment", "adjustment"]
                ),
                "is_disputed_payment": is_relevant,
            })

        # settlement records: only some complaints have one
        if random.random() < 0.35:
            settlement_records.append({
                "complaint_id": cid, "company": company,
                "settlement_type": "paid_in_full" if outcome == "verified" else random.choice(
                    ["settled_for_less", "charged_off", "disputed_no_settlement"]
                ),
                "settlement_date": random_date_within(900, 60),
                "settlement_amount": amount if outcome == "verified" else round(amount * 0.6, 2),
                "settlement_confirmed_by_creditor": outcome == "verified",
            })

    _write_csv(os.path.join(PROJECT_ROOT, "output", "mock_payment_records.csv"), payment_records)
    _write_csv(os.path.join(PROJECT_ROOT, "output", "mock_transaction_history.csv"), transaction_history)
    _write_csv(os.path.join(PROJECT_ROOT, "output", "mock_settlement_records.csv"), settlement_records)

    # gateway summary
    summary = []
    for r in payment_records:
        m = r["matches_consumer_claim"]
        gw = "Yes" if m is True else ("No" if m is False else "Ambiguous - route to human review")
        summary.append({
            "complaint_id": r["complaint_id"],
            "company": r["company"],
            "payment_verified_gateway_input": gw,
        })
    _write_csv(os.path.join(PROJECT_ROOT, "output", "gateway_verification_summary.csv"), summary)

    from collections import Counter
    print("\nPayment record outcomes:")
    print(Counter(
        "matches" if r["matches_consumer_claim"] is True
        else "no_match" if r["matches_consumer_claim"] is False
        else "ambiguous"
        for r in payment_records
    ))
    print(f"\nTransaction history rows: {len(transaction_history)}")
    print(f"Settlement records: {len(settlement_records)} (not every complaint has one)")
    print("\nGateway input distribution:")
    print(Counter(s["payment_verified_gateway_input"] for s in summary))


def _write_csv(path, rows):
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} rows to {path}")


if __name__ == "__main__":
    main()