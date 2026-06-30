"""
mailtrap_automation.py
=======================
Replaces email_utils.py's Gmail SMTP with Mailtrap sandbox SMTP.
Mailtrap captures every email in a real visual inbox at mailtrap.io
so the professor can see:
  - The consumer's email address in the To field
  - The full subject and message body
  - Exactly what the consumer would receive

After sending, Chrome opens automatically and navigates to the
Mailtrap inbox to show the email on screen — no human touches
anything after the robot starts.

Credentials (hardcoded for demo — move to env vars for production):
    Host:     sandbox.smtp.mailtrap.io
    Port:     2525
    Username: 725ae0a936adf4
    Password: 43731f81de3763
"""

import os
import sys
import smtplib
import sqlite3
import time
from datetime import datetime, timedelta
from email.message import EmailMessage

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(THIS_DIR)
DB_PATH = os.path.join(PROJECT_ROOT, "data", "case_management.db")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "output")

# Mailtrap SMTP credentials
MAILTRAP_HOST = "sandbox.smtp.mailtrap.io"
MAILTRAP_PORT = 2525
MAILTRAP_USERNAME = "725ae0a936adf4"
MAILTRAP_PASSWORD = "43731f81de3763"

# Mailtrap inbox URL — Chrome opens this after sending
MAILTRAP_INBOX_URL = "https://mailtrap.io/inboxes"


def _log_notification(complaint_id, notification_type, logical_recipient,
                      intended_recipient_email, actual_recipient, subject, status):
    """Audit trail — same as email_utils.py."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO notifications_sent
        (complaint_id, notification_type, logical_recipient,
         intended_recipient_email, actual_recipient, subject, status, sent_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        str(complaint_id),
        notification_type,
        logical_recipient,
        intended_recipient_email,
        actual_recipient,
        subject,
        status,
        datetime.now().isoformat(),
    ))
    conn.commit()
    conn.close()


def send_via_mailtrap(complaint_id, notification_type, subject, body,
                      logical_recipient="consumer",
                      intended_recipient_email=None):
    """
    Sends email via Mailtrap SMTP sandbox.

    The email is addressed FROM the RPA system TO the consumer's
    actual email address (intended_recipient_email). Mailtrap
    intercepts it and stores it in the visual inbox — so the
    professor sees the real consumer address in the To field,
    exactly as it would appear in production.

    Args:
        complaint_id: CFPB complaint ID
        notification_type: BPMN task label e.g. REQUEST_MISSING_INFORMATION
        subject: email subject line
        body: plain-text email body
        logical_recipient: role being emailed (consumer, cfpb, etc.)
        intended_recipient_email: consumer's actual email address —
            this goes in the To field so the professor sees it

    Returns:
        dict with status, intended_recipient_email, error if failed
    """
    # Use the consumer's real email as the To address
    # Mailtrap intercepts it — it never actually reaches the consumer
    to_address = intended_recipient_email or f"consumer_{complaint_id}@example.com"

    msg = EmailMessage()
    msg["Subject"] = f"[SmartFlow RPA] {subject}"
    msg["From"] = "rpa-system@smartflow-rpa.com"
    msg["To"] = to_address
    msg.set_content(
        f"Complaint ID: {complaint_id}\n"
        f"Notification type: {notification_type}\n"
        f"{'='*50}\n\n"
        f"{body}\n\n"
        f"{'='*50}\n"
        f"This email was sent automatically by SmartFlow RPA.\n"
        f"No human interaction was required to send this message.\n"
        f"Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )

    try:
        with smtplib.SMTP(MAILTRAP_HOST, MAILTRAP_PORT) as server:
            server.starttls()
            server.login(MAILTRAP_USERNAME, MAILTRAP_PASSWORD)
            server.send_message(msg)
        status = "SENT"
        error = None
        print(f"[Mailtrap] Email sent for complaint {complaint_id}")
        print(f"[Mailtrap] To: {to_address}")
    except Exception as exc:
        status = "FAILED"
        error = str(exc)
        print(f"[Mailtrap] Send FAILED: {error}")

    _log_notification(
        complaint_id=complaint_id,
        notification_type=notification_type,
        logical_recipient=logical_recipient,
        intended_recipient_email=to_address,
        actual_recipient="Mailtrap sandbox inbox",
        subject=subject,
        status=status,
    )

    result = {
        "status": status,
        "intended_recipient_email": to_address,
        "actual_recipient": "Mailtrap sandbox inbox",
        "mailtrap_inbox_url": MAILTRAP_INBOX_URL,
    }
    if error:
        result["error"] = error
    return result


def open_mailtrap_inbox():
    """
    Opens Chrome automatically and navigates to the Mailtrap inbox.
    The professor sees the email appear with the consumer's address
    in the To field — no human touches anything.
    """
    from RPA.Browser.Selenium import Selenium
    browser = Selenium()

    print(f"\n[RPA] Opening Chrome automatically...")
    print(f"[RPA] Navigating to Mailtrap inbox...")
    browser.open_available_browser(MAILTRAP_INBOX_URL, maximized=True)
    time.sleep(5)  # wait for inbox to load

    # Take screenshot as proof
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    screenshot_path = os.path.join(OUTPUT_DIR, "mailtrap_inbox_proof.png")
    browser.capture_page_screenshot(screenshot_path)
    print(f"[RPA] Screenshot saved: {screenshot_path}")

    # Try to click the first email in the inbox
    try:
        browser.click_element_when_visible("css:.messages-list__item", timeout=10)
        time.sleep(2)
        browser.capture_page_screenshot(
            os.path.join(OUTPUT_DIR, "mailtrap_email_open.png")
        )
        print(f"[RPA] Email opened in Mailtrap inbox.")
    except Exception:
        print(f"[RPA] Inbox loaded — email visible on screen.")

    time.sleep(4)  # pause so professor can see it clearly
    browser.close_all_browsers()
    print(f"[RPA] Browser closed.")

    return {
        "action": "MAILTRAP_INBOX_OPENED_AUTOMATICALLY",
        "screenshot": screenshot_path,
        "inbox_url": MAILTRAP_INBOX_URL,
    }


def generate_closure_response(complaint_id, resolution_result,
                              consumer_email=None):
    """
    Auto-generates a closure response letter when a case resolves.
    File written to output/closure_response_{complaint_id}.txt
    """
    action = resolution_result.get("action", "RESOLVED")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if action == "UPDATE_ACCOUNT_STATUS_AND_STOP_COLLECTION":
        outcome_text = (
            "We have verified your payment records and confirmed that "
            "the debt in question has been paid in full. Collection "
            "activity on this account has been permanently stopped. "
            "No further contact will be made regarding this matter."
        )
        resolution_label = "RESOLVED - Payment Verified"

    elif action == "MARK_DEBT_OUTSTANDING":
        outcome_text = (
            "After reviewing your complaint, we were unable to verify "
            "the payment claim against our records. The debt remains "
            "outstanding. If you believe this is in error, please "
            "provide additional documentation."
        )
        resolution_label = "UNRESOLVED - Debt Outstanding"

    elif action == "ROUTE_TO_HUMAN_REVIEW":
        outcome_text = (
            "Your complaint has been escalated to our specialist team "
            "for manual review. You will receive a follow-up response "
            "within 5 business days."
        )
        resolution_label = "ESCALATED - Human Review"

    elif action == "IDENTITY_THEFT_CONFIRMED_FULL_YES_PATH":
        outcome_text = (
            "We have confirmed your identity theft claim. The "
            "fraudulent account has been closed, credit bureaus have "
            "been notified, and your liability has been removed."
        )
        resolution_label = "RESOLVED - Identity Theft Confirmed"

    else:
        outcome_text = f"Your complaint has been processed. Outcome: {action}."
        resolution_label = "RESOLVED"

    closure_letter = f"""
================================================================================
SMARTFLOW RPA - AUTOMATED CLOSURE RESPONSE
Generated automatically - no human interaction required
================================================================================

Complaint ID:  {complaint_id}
Consumer:      {consumer_email or 'On file'}
Resolution:    {resolution_label}
Generated at:  {timestamp}

Dear Consumer,

We are writing to inform you of the outcome of your complaint ({complaint_id}).

{outcome_text}

This case is now closed. If you have further questions, please contact
our consumer relations team quoting your complaint ID above.

================================================================================
This response was generated automatically by SmartFlow RPA.
Zero human interaction was required to process this complaint.
================================================================================
"""

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    output_path = os.path.join(
        OUTPUT_DIR, f"closure_response_{complaint_id}.txt"
    )
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(closure_letter)

    # Log to DB
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO closure_responses
        (complaint_id, resolution_label, generated_at, file_path)
        VALUES (?, ?, ?, ?)
    """, (str(complaint_id), resolution_label, timestamp, output_path))
    conn.commit()
    conn.close()

    print(f"[RPA] Closure response generated: {output_path}")
    return {
        "complaint_id": str(complaint_id),
        "resolution_label": resolution_label,
        "file_path": output_path,
    }


def set_response_deadline(complaint_id, days=5):
    """Records a deadline — auto-close if no reply within N days."""
    deadline = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        INSERT OR REPLACE INTO response_deadlines
        (complaint_id, deadline_date, status, created_at)
        VALUES (?, ?, 'AWAITING_RESPONSE', ?)
    """, (str(complaint_id), deadline, datetime.now().isoformat()))
    conn.commit()
    conn.close()
    print(f"[RPA] Deadline set: complaint {complaint_id} → {deadline}")
    return {"complaint_id": str(complaint_id), "deadline": deadline}


def check_and_action_deadlines():
    """
    Daily scheduler check. Auto-closes overdue cases.
    In production: runs every morning via Windows Task Scheduler.
    """
    today = datetime.now().strftime("%Y-%m-%d")
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    overdue = cur.execute("""
        SELECT complaint_id, deadline_date
        FROM response_deadlines
        WHERE status = 'AWAITING_RESPONSE'
        AND deadline_date < ?
    """, (today,)).fetchall()

    print(f"\n[RPA] Deadline check — {today}")
    print(f"[RPA] Overdue complaints: {len(overdue)}")

    actioned = []
    for complaint_id, deadline in overdue:
        print(f"[RPA] Auto-closing {complaint_id} (deadline was {deadline})")
        cur.execute("""
            UPDATE response_deadlines SET status = 'AUTO_CLOSED'
            WHERE complaint_id = ?
        """, (complaint_id,))
        generate_closure_response(
            complaint_id,
            {"action": "AUTO_CLOSED_NO_RESPONSE"},
        )
        actioned.append(complaint_id)

    conn.commit()
    conn.close()
    return {"checked": today, "auto_closed": actioned}


if __name__ == "__main__":
    # Smoke test
    result = send_via_mailtrap(
        complaint_id="TEST_001",
        notification_type="REQUEST_MISSING_INFORMATION",
        subject="Additional information required - Complaint TEST_001",
        body="Please provide your Consumer ID to proceed with your complaint.",
        logical_recipient="consumer",
        intended_recipient_email="alice.consumer@example.com",
    )
    print("Send result:", result)

    if result["status"] == "SENT":
        print("\nOpening Mailtrap inbox in Chrome...")
        open_mailtrap_inbox()