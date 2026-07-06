"""
email_utils.py
===============
Real SMTP email sending for BPMN Send Tasks.

Credentials are read from environment variables - never hardcoded.

Mailtrap sandbox (default, safe for testing):
    SMTP_HOST              - e.g. sandbox.smtp.mailtrap.io
    SMTP_PORT              - e.g. 587
    SMTP_USERNAME           - Mailtrap inbox username
    SMTP_PASSWORD           - Mailtrap inbox password
    TEST_RECIPIENT_EMAIL    - the inbox all notifications go to

Real Gmail (only if SMTP_USERNAME/SMTP_PASSWORD are not set):
    GMAIL_ADDRESS           - the sending Gmail account
    GMAIL_APP_PASSWORD      - 16-character app password
    TEST_RECIPIENT_EMAIL    - the inbox all notifications go to
"""

import os
import smtplib
import sqlite3
from datetime import datetime
from email.message import EmailMessage

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(THIS_DIR)
DB_PATH = os.path.join(PROJECT_ROOT, "data", "case_management.db")

SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", 465))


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


def _get_credentials():
    """
    Resolves SMTP credentials. Prefers SMTP_USERNAME/SMTP_PASSWORD
    (Mailtrap or any generic SMTP provider). Falls back to
    GMAIL_ADDRESS/GMAIL_APP_PASSWORD if those aren't set.
    """
    username = os.environ.get("SMTP_USERNAME")
    password = os.environ.get("SMTP_PASSWORD")
    if username and password:
        return username, password

    gmail_address = _get_required_env("GMAIL_ADDRESS")
    gmail_app_password = _get_required_env("GMAIL_APP_PASSWORD")
    return gmail_address, gmail_app_password


def _log_notification(complaint_id, notification_type, logical_recipient,
                      intended_recipient_email, actual_recipient, subject, status):
    """
    Audit trail: every notification attempt (sent or failed) is recorded.

    Three recipient fields tracked:
      - logical_recipient: the ROLE being emailed
      - intended_recipient_email: the REAL per-complaint email the system
        identified - proves per-consumer address resolution works
      - actual_recipient: where the email ACTUALLY went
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
    Sends a real email via SMTP (Mailtrap sandbox or Gmail) and logs the
    attempt to the audit table. Single entry point for every BPMN Send
    Task in the workflow.

    Args:
        complaint_id: the CFPB complaint ID this notification relates to
        notification_type: short label matching the BPMN task name
        subject: email subject line
        body: plain-text email body
        logical_recipient: who the workflow is emailing
        intended_recipient_email: the REAL per-complaint email address
            this notification would go to in production. Logged for audit
            traceability but does NOT determine the real envelope recipient.

    Returns:
        dict with keys: status ("SENT" or "FAILED"), actual_recipient,
        intended_recipient_email, error (only present if status == "FAILED")
    """
    username, password = _get_credentials()
    test_recipient = _get_required_env("TEST_RECIPIENT_EMAIL")

    msg = EmailMessage()
    msg["Subject"] = f"[RPA-SIM][{notification_type}] {subject}"
    msg["From"] = username
    msg["To"] = test_recipient
    msg.set_content(
        f"--- SIMULATED RECIPIENT: {logical_recipient} (complaint {complaint_id}) ---\n"
        f"--- Intended real recipient (not used as envelope address): "
        f"{intended_recipient_email or 'not provided'} ---\n"
        f"--- This is a test-environment send; real complaint contact "
        f"info is never used as the actual destination. ---\n\n"
        f"{body}"
    )

    try:
        if SMTP_PORT == 465:
            # Implicit SSL (Gmail-style)
            with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT) as server:
                server.login(username, password)
                server.send_message(msg)
        else:
            # STARTTLS (Mailtrap sandbox and most other providers)
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
                server.starttls()
                server.login(username, password)
                server.send_message(msg)
        status = "SENT"
        error = None
    except Exception as exc:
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