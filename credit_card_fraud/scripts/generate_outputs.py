import json
from pathlib import Path
from datetime import datetime


def generate_outputs():
    base = Path(__file__).resolve().parents[1]
    result_file = base / "output" / "case_result.json"
    report_folder = base / "output" / "generated_reports"
    report_folder.mkdir(exist_ok=True)

    with open(result_file, "r", encoding="utf-8") as file:
        case = json.load(file)

    complaint_id = case.get("complaint_id", "")
    customer_id = case.get("customer_id", "")
    fraud_score = case.get("fraud_score", "")
    decision = case.get("decision", "")
    resolution = case.get("resolution_action", "")
    amount = case.get("total_amount", "")
    card_status = case.get("card_status", "")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    investigation_summary = f"""
INVESTIGATION SUMMARY

Generated at: {timestamp}

Complaint ID: {complaint_id}
Customer ID: {customer_id}
Total Amount: {amount}
Fraud Score: {fraud_score}
Decision: {decision}
Resolution Action: {resolution}
Card Status: {card_status}

Summary:
The fraud complaint was processed automatically by the RPA workflow.
The workflow evaluated transaction indicators, card status, location risk,
merchant risk, and fraud score. The final result was recorded and used
to update the simulated bank systems.
"""

    customer_notification = f"""
CUSTOMER NOTIFICATION

Dear Customer,

Your credit card fraud complaint has been reviewed.

Complaint ID: {complaint_id}
Decision: {decision}
Resolution: {resolution}

If a refund or replacement card was required, the related request has been
processed in the bank system.

Kind regards,
SmartFlow Bank Fraud Team
"""

    audit_log = {
        "timestamp": timestamp,
        "complaint_id": complaint_id,
        "customer_id": customer_id,
        "fraud_score": fraud_score,
        "decision": decision,
        "resolution_action": resolution,
        "card_status": card_status,
        "output_files_created": [
            "investigation_summary.txt",
            "customer_notification.txt",
            "audit_log.json"
        ]
    }

    (report_folder / "investigation_summary.txt").write_text(investigation_summary, encoding="utf-8")
    (report_folder / "customer_notification.txt").write_text(customer_notification, encoding="utf-8")

    with open(report_folder / "audit_log.json", "w", encoding="utf-8") as file:
        json.dump(audit_log, file, indent=4)

    print("Generated investigation summary, customer notification, and audit log.")


if __name__ == "__main__":
    generate_outputs()