"""
email_utils.py
===============
Real SMTP email sending for BPMN Send Tasks (e.g. "Request missing
information", "Send consumer rights notification", "Send final response
to consumer and CFPB").

Per project decision: this is REAL email delivery, not a simulation -
the professor asked to see actual implementation of these notification
steps. However, every email is routed to a single TEST RECIPIENT
mailbox regardless of which complaint/branch triggered it. The
"logical_recipient" the workflow thinks it's emailing (e.g. "consumer",
"cfpb", "credit_bureau") is recorded for audit purposes, but the real
envelope recipient is always the test mailbox. Real CFPB consumer data
is never used as an actual email destination.

Credentials are read from environment variables - never hardcoded,
never committed to the repo:

    GMAIL_ADDRESS         - the sending Gmail account
    GMAIL_APP_PASSWORD    - 16-character app password (NOT your normal
                             Gmail password - see Google Account >
                             Security > App Passwords, requires 2-Step
                             Verification enabled first)
    TEST_RECIPIENT_EMAIL  - the single mailbox all notifications go to

Set these before running, e.g. in PowerShell:
    $env:GMAIL_ADDRESS = "your.sending.account@gmail.com"
    $env:GMAIL_APP_PASSWORD = "xxxxxxxxxxxxxxxx"
    $env:TEST_RECIPIENT_EMAIL = "professors.test.mailbox@example.com"

Or put them in a .env file (gitignored) and load with python-dotenv.
"""

import os
import smtplib
import sqlite3
from datetime import datetime
from email.message import EmailMessage

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(THIS_DIR)
DB_PATH = os.path.join(PROJECT_ROOT, "data", "case_management.db")

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465  # SSL


class EmailConfigError(RuntimeError):
    """Raised when required SMTP environment variables are missing."""


def _get_required_env(name):
    value = os.environ.get(name)
    if not value:
        raise EmailConfigError(
            f"Missing required environment variable: {name}. "
            f"See email_utils.py docstring for setup instructions."
        )
    return value


def _log_notification(complaint_id, notification_type, logical_recipient,
                        actual_recipient, subject, status):
    """
    Audit trail: every notification attempt (sent or failed) is recorded
    in the notifications_sent table, independent of whether the SMTP
    send itself succeeded. This is what you'd show the professor as
    proof the workflow actually fired the Send Task, separate from
    proof the email itself delivered.
    """
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO notifications_sent
        (complaint_id, notification_type, logical_recipient,
         actual_recipient, subject, status, sent_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        str(complaint_id),
        notification_type,
        logical_recipient,
        actual_recipient,
        subject,
        status,
        datetime.now().isoformat(),
    ))
    conn.commit()
    conn.close()


def send_notification_email(complaint_id, notification_type, subject, body,
                              logical_recipient="consumer"):
    """
    Sends a real email via Gmail SMTP and logs the attempt to the audit
    table. This is the single entry point every BPMN Send Task in the
    workflow should call.

    Args:
        complaint_id: the CFPB complaint ID this notification relates to
        notification_type: short label matching the BPMN task name, e.g.
            "REQUEST_MISSING_INFORMATION", "CONSUMER_RIGHTS_NOTIFICATION",
            "FINAL_RESPONSE", "CREDIT_BUREAU_NOTIFICATION"
        subject: email subject line
        body: plain-text email body
        logical_recipient: who the workflow *thinks* it's emailing
            ("consumer", "cfpb", "credit_bureau", etc.) - recorded for
            audit traceability, but does NOT determine the real envelope
            recipient (see module docstring)

    Returns:
        dict with keys: status ("SENT" or "FAILED"), actual_recipient,
        error (only present if status == "FAILED")
    """
    gmail_address = _get_required_env("GMAIL_ADDRESS")
    gmail_app_password = _get_required_env("GMAIL_APP_PASSWORD")
    test_recipient = _get_required_env("TEST_RECIPIENT_EMAIL")

    msg = EmailMessage()
    msg["Subject"] = f"[RPA-SIM][{notification_type}] {subject}"
    msg["From"] = gmail_address
    msg["To"] = test_recipient
    msg.set_content(
        f"--- SIMULATED RECIPIENT: {logical_recipient} (complaint {complaint_id}) ---\n"
        f"--- This is a test-environment send; real complaint contact info is never used. ---\n\n"
        f"{body}"
    )

    try:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT) as server:
            server.login(gmail_address, gmail_app_password)
            server.send_message(msg)
        status = "SENT"
        error = None
    except Exception as exc:  # noqa: BLE001 - log any SMTP failure to audit trail
        status = "FAILED"
        error = str(exc)

    _log_notification(
        complaint_id=complaint_id,
        notification_type=notification_type,
        logical_recipient=logical_recipient,
        actual_recipient=test_recipient,
        subject=subject,
        status=status,
    )

    result = {"status": status, "actual_recipient": test_recipient}
    if error:
        result["error"] = error
    return result
