"""
email_poller.py
================
Polls Gmail inbox via IMAP for customer reply emails and extracts
structured answers to continue the workflow.

Each loop collects only what is needed at that stage:
  Loop 1 - Completeness:    card_number, card_reported_lost_stolen
  Loop 2 - Identification:  government_id, signed_dispute_form,
                             card_compromised
  Loop 3 - Transactions:    transactions list, total_amount,
                             multiple_transactions
"""

import imaplib
import email
import os
import time
import re
from datetime import datetime
from email.header import decode_header

IMAP_HOST = "imap.gmail.com"
IMAP_PORT = 993
POLL_INTERVAL_SECONDS = 3
MAX_WAIT_SECONDS = 60 * 60 * 24 * 14


class EmailPollerError(RuntimeError):
    pass


def _get_required_env(name):
    value = os.environ.get(name)
    if not value:
        raise EmailPollerError(
            f"Missing required environment variable: {name}."
        )
    return value


def _connect_to_inbox():
    gmail_address = _get_required_env("GMAIL_ADDRESS")
    gmail_app_password = _get_required_env("GMAIL_APP_PASSWORD")
    mail = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT)
    mail.login(gmail_address, gmail_app_password)
    mail.select("inbox")
    return mail


def _decode_subject(msg):
    subject = msg.get("Subject", "")
    decoded = decode_header(subject)
    parts = []
    for part, encoding in decoded:
        if isinstance(part, bytes):
            parts.append(part.decode(encoding or "utf-8", errors="replace"))
        else:
            parts.append(part)
    return " ".join(parts)


def _get_email_body(msg):
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                payload = part.get_payload(decode=True)
                if payload:
                    body += payload.decode("utf-8", errors="replace")
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            body = payload.decode("utf-8", errors="replace")
    return body.strip()


def _extract_reply_only(body):
    separators = [
        "--- SIMULATED RECIPIENT",
        "On ",
        "________________________________",
        "From:",
    ]
    for sep in separators:
        if sep in body:
            body = body[:body.index(sep)]
    return body.strip()


def _is_yes(value):
    """Returns True if value means yes/confirmed."""
    return value.strip().lower() in [
        "yes", "y", "true", "confirmed",
        "compromised", "lost", "stolen"
    ]


def poll_for_reply(complaint_id, timeout_seconds=MAX_WAIT_SECONDS):
    start_time = time.time()
    search_subject = str(complaint_id)
    print(f"[EmailPoller] Waiting for reply to case {complaint_id}...")
    print(f"[EmailPoller] Checking every {POLL_INTERVAL_SECONDS}s")

    while True:
        elapsed = time.time() - start_time
        if elapsed >= timeout_seconds:
            print(f"[EmailPoller] Timeout reached for case {complaint_id}")
            return {
                "found": False,
                "body": "",
                "received_at": None,
                "timed_out": True,
            }

        try:
            mail = _connect_to_inbox()
            _, message_ids = mail.search(None, f'SUBJECT "{search_subject}"')
            ids = message_ids[0].split()
            if ids:
                _, msg_data = mail.fetch(ids[-1], "(RFC822)")
                raw = msg_data[0][1]
                msg = email.message_from_bytes(raw)
                subject = _decode_subject(msg)
                body = _get_email_body(msg)
                if body and ("Re:" in subject or search_subject in subject):
                    reply_body = _extract_reply_only(body)
                    if reply_body:
                        print(
                            f"[EmailPoller] Reply received for case {complaint_id}"
                        )
                        mail.logout()
                        return {
                            "found": True,
                            "body": reply_body,
                            "received_at": datetime.now().isoformat(),
                            "timed_out": False,
                        }
            mail.logout()
        except Exception as exc:
            print(f"[EmailPoller] Connection error: {exc}. Retrying...")

        time.sleep(POLL_INTERVAL_SECONDS)


# ---------------------------------------------------------------------------
# LOOP 1 — Completeness extractor
# Collects ONLY: card_number, card_reported_lost_stolen
# Consumer ID comes from system, narrative already in complaint,
# complaint type auto-classified, account number not needed
# ---------------------------------------------------------------------------

def extract_completeness_fields(body):
    result = {
        "card_number":               "",
        "card_reported_lost_stolen": False,
        "fields_found":              [],
    }

    card_match = re.search(
        r"Card [Nn]umber\s*[:\-]\s*(.+)",
        body, re.IGNORECASE
    )
    if card_match:
        value = card_match.group(1).strip()
        if value:
            result["card_number"] = value
            result["fields_found"].append("card_number")

    lost_match = re.search(
        r"Card reported lost or stolen\s*[:\-]\s*(.+)",
        body, re.IGNORECASE
    )
    if lost_match:
        result["card_reported_lost_stolen"] = _is_yes(lost_match.group(1))
        result["fields_found"].append("card_reported_lost_stolen")

    return result


# ---------------------------------------------------------------------------
# LOOP 2 — Identification extractor
# Collects ONLY: government_id, signed_dispute_form, card_compromised
# ---------------------------------------------------------------------------

def extract_identity_confirmation(body):
    result = {
        "government_id":       False,
        "signed_dispute_form": False,
        "card_compromised":    False,
        "fields_found":        [],
    }

    submitted_keywords = [
        "submitted", "yes", "attached", "provided", "done"
    ]

    doc_patterns = {
        "government_id":
            r"Government ID\s*[:\-]\s*(.+)",
        "signed_dispute_form":
            r"(Signed Dispute Form|Dispute Form|Declaration Form)\s*[:\-]\s*(.+)",
    }

    for field, pattern in doc_patterns.items():
        match = re.search(pattern, body, re.IGNORECASE)
        if match:
            value = match.group(match.lastindex).strip().lower()
            if any(kw in value for kw in submitted_keywords):
                result[field] = True
                result["fields_found"].append(field)

    comp_match = re.search(
        r"Card compromised\s*[:\-]\s*(.+)",
        body, re.IGNORECASE
    )
    if comp_match:
        result["card_compromised"] = _is_yes(comp_match.group(1))
        result["fields_found"].append("card_compromised")

    return result


# ---------------------------------------------------------------------------
# LOOP 3 — Transaction extractor
# Collects ONLY: transactions list, total_amount, multiple_transactions
# ---------------------------------------------------------------------------

def extract_transaction_details(body):
    transactions = []

    date_matches     = list(re.finditer(r"Date\s*[:\-]\s*(.+)",        body, re.IGNORECASE))
    merchant_matches = list(re.finditer(r"Merchant\s*[:\-]\s*(.+)",    body, re.IGNORECASE))
    amount_matches   = list(re.finditer(r"Amount\s*[:\-]\s*([\d.,]+)", body, re.IGNORECASE))
    location_matches = list(re.finditer(r"Location\s*[:\-]\s*(.+)",    body, re.IGNORECASE))

    count = max(
        len(date_matches),
        len(merchant_matches),
        len(amount_matches),
        0,
    )

    for i in range(count):
        tx = {
            "date":
                date_matches[i].group(1).strip()
                if i < len(date_matches) else "",
            "merchant":
                merchant_matches[i].group(1).strip()
                if i < len(merchant_matches) else "",
            "amount":
                amount_matches[i].group(1).strip()
                if i < len(amount_matches) else "0",
            "location":
                location_matches[i].group(1).strip()
                if i < len(location_matches) else "",
        }
        transactions.append(tx)

    total_amount = 0.0
    for tx in transactions:
        try:
            total_amount += float(tx["amount"].replace(",", ""))
        except ValueError:
            pass

    return {
        "transactions":          transactions,
        "transactions_provided": len(transactions) > 0,
        "count":                 len(transactions),
        "total_amount":          total_amount,
        "multiple_transactions": len(transactions) > 1,
    }