"""
email_utils.py
===============
Real SMTP email sending for BPMN Send Tasks in the Credit Card Fraud
workflow:
  - Request missing information (completeness sub-process)
  - Request identity documents (identification sub-process)
  - Request disputed transaction information
  - Send final response to consumer and CFPB
  - Generate closure notice

Per project decision: this is REAL email delivery, not a simulation.
However, every email is routed to a single TEST RECIPIENT mailbox
regardless of which complaint/branch triggered it. The logical_recipient
the workflow thinks it's emailing (e.g. "consumer", "cfpb") is recorded
for audit purposes, but the real envelope recipient is always the test
mailbox. Real consumer data is never used as an actual email destination.

Credentials are read from environment variables - never hardcoded:

    GMAIL_ADDRESS         - the sending Gmail account
    GMAIL_APP_PASSWORD    - 16-character app password (NOT your normal
                             Gmail password - see Google Account >
                             Security > App Passwords)
    TEST_RECIPIENT_EMAIL  - the single mailbox all notifications go to

Set these before running, e.g. in PowerShell:
    $env:GMAIL_ADDRESS = "workflowautomation12@gmail.com"
    $env:GMAIL_APP_PASSWORD = "xxxxxxxxxxxxxxxx"
    $env:TEST_RECIPIENT_EMAIL = "workflowautomation12@gmail.com"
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
                      intended_recipient_email, actual_recipient, subject,
                      status):
    """
    Audit trail: every notification attempt (sent or failed) is recorded
    in the notifications_sent table, independent of whether the SMTP
    send itself succeeded.

    Three different recipient fields are tracked, on purpose:
      - logical_recipient: the ROLE the workflow is emailing
        ("consumer", "cfpb")
      - intended_recipient_email: the REAL per-complaint email address
        the system identified - this is what production would actually
        send to. Proves the system correctly resolves a different address
        per consumer, not one hardcoded value.
      - actual_recipient: where the email envelope ACTUALLY went - always
        the test mailbox in this environment, per the safety constraint
        that no real consumer ever receives an email from this prototype.
    """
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


def send_notification_email(complaint_id, notification_type, subject, body,
                             logical_recipient="consumer",
                             intended_recipient_email=None):
    """
    Sends a real email via Gmail SMTP and logs the attempt to the audit
    table. This is the single entry point every BPMN Send Task calls.

    Args:
        complaint_id:               the fraud case ID this notification
                                    relates to
        notification_type:          short label matching the BPMN task
                                    name, e.g.
                                    "REQUEST_MISSING_INFORMATION",
                                    "REQUEST_IDENTITY_DOCUMENTS",
                                    "FINAL_RESPONSE_CONSUMER_CFPB",
                                    "GENERATE_CLOSURE_NOTICE"
        subject:                    email subject line
        body:                       plain-text email body
        logical_recipient:          who the workflow thinks it's emailing
                                    ("consumer", "cfpb") - recorded for
                                    audit traceability only
        intended_recipient_email:   the REAL per-complaint email address
                                    this notification would go to in
                                    production. Does NOT determine the
                                    real envelope recipient, but gets
                                    logged so the audit trail shows the
                                    system correctly resolved a different
                                    address per complaint.

    Returns:
        dict with keys: status ("SENT" or "FAILED"), actual_recipient,
        intended_recipient_email, error (only present if status == "FAILED")
    """
    gmail_address = _get_required_env("GMAIL_ADDRESS")
    gmail_app_password = _get_required_env("GMAIL_APP_PASSWORD")
    test_recipient = _get_required_env("TEST_RECIPIENT_EMAIL")

    msg = EmailMessage()
    msg["Subject"] = f"[WORKFLOW-AUTOMATION][{notification_type}] {subject}"
    msg["From"] = gmail_address
    msg["To"] = test_recipient
    msg.set_content(
        f"--- SIMULATED RECIPIENT: {logical_recipient} "
        f"(complaint {complaint_id}) ---\n"
        f"--- Intended real recipient (not used as envelope address): "
        f"{intended_recipient_email or 'not provided'} ---\n"
        f"--- This is a test-environment send; real complaint contact "
        f"info is never used as the actual destination. ---\n\n"
        f"{body}"
    )

    try:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT) as server:
            server.login(gmail_address, gmail_app_password)
            server.send_message(msg)
        status = "SENT"
        error = None
    except Exception as exc:  # noqa: BLE001
        status = "FAILED"
        error = str(exc)

    _log_notification(
        complaint_id=complaint_id,
        notification_type=notification_type,
        logical_recipient=logical_recipient,
        intended_recipient_email=intended_recipient_email,
        actual_recipient=test_recipient,
        subject=subject,
        status=status,
    )

    result = {
        "status": status,
        "actual_recipient": test_recipient,
        "intended_recipient_email": intended_recipient_email,
    }
    if error:
        result["error"] = error
    return result