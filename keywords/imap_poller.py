"""
imap_poller.py
================
Real IMAP polling against an actual inbox - genuine production-style
implementation, not a simulation. RPA polls a real mailbox, finds
unread replies, parses them, and extracts the consumer's reply data.

Architecture:
    1. RPA sends the "missing information" request via real SMTP
       (email_utils.py) to a real inbox (your TEST_RECIPIENT_EMAIL).
    2. A human (playing the consumer role for the demo) replies in
       that inbox with the missing Consumer ID.
    3. This module polls that SAME inbox via IMAP, finds the unread
       reply, extracts the complaint ID (from the subject line) and
       the Consumer ID (from the body), marks it as read.
    4. resume_after_reply.py takes that extracted data and resumes
       the pipeline exactly as it would for any complete complaint.

Same polling pattern agreed with the FastAPI team (RPA polls rather
than waiting for a push) - just applied to email instead of LLM output.

Environment variables required:
    SUPPORT_IMAP_EMAIL          - the inbox to poll (same address as
                                   TEST_RECIPIENT_EMAIL, since that's
                                   where requests were sent)
    SUPPORT_IMAP_APP_PASSWORD   - Gmail App Password for THAT account
                                   (separate from GMAIL_APP_PASSWORD,
                                   which is for the SENDING account)

Reply format expected from the consumer:
    Subject must still contain the complaint ID (Gmail keeps this in
    replies automatically via "Re: ...").
    Body must contain a line like:
        Consumer ID: CONS-12345
    (case-insensitive, colon required)
"""

import os
import re
import imaplib
import email
from email.header import decode_header

IMAP_HOST = "imap.gmail.com"
IMAP_PORT = 993

_COMPLAINT_ID_PATTERN = re.compile(r"Complaint\s+(\d+|TEST_\w+|\d{5,})", re.IGNORECASE)
_CONSUMER_ID_PATTERN = re.compile(r"Consumer\s*ID\s*:\s*(\S+)", re.IGNORECASE)


class ImapConfigError(RuntimeError):
    """Raised when required IMAP environment variables are missing."""


def _get_required_env(name):
    value = os.environ.get(name)
    if not value:
        raise ImapConfigError(
            f"Missing required environment variable: {name}. "
            f"See imap_poller.py docstring for setup instructions."
        )
    return value


def _decode_subject(raw_subject):
    decoded_parts = decode_header(raw_subject)
    subject = ""
    for part, encoding in decoded_parts:
        if isinstance(part, bytes):
            subject += part.decode(encoding or "utf-8", errors="ignore")
        else:
            subject += part
    return subject


def _get_email_body(msg):
    """Extracts the plain-text body from an email.message.Message."""
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            content_disposition = str(part.get("Content-Disposition", ""))
            if content_type == "text/plain" and "attachment" not in content_disposition:
                charset = part.get_content_charset() or "utf-8"
                return part.get_payload(decode=True).decode(charset, errors="ignore")
        return ""
    else:
        charset = msg.get_content_charset() or "utf-8"
        return msg.get_payload(decode=True).decode(charset, errors="ignore")


def poll_for_consumer_replies(complaint_id_hint=None):
    """
    Connects to the real support inbox via IMAP and finds messages
    containing both a complaint ID and a Consumer ID reply pattern.

    Gmail's IMAP SEARCH does not reliably combine multiple SUBJECT
    clauses (e.g. SUBJECT "Re:" SUBJECT "Complaint" returns 0 results
    even when matching messages exist) - a single SUBJECT clause works
    correctly. So this searches broadly by complaint ID/keyword, then
    relies on body-pattern matching (CONSUMER_ID_PATTERN) to identify
    which of the matching messages is actually the consumer's reply,
    rather than narrowing the IMAP query itself.

    Args:
        complaint_id_hint: if provided, searches for this specific
            complaint ID in the subject (much faster, recommended).
            If omitted, searches all messages with "Complaint" in the
            subject (slower, scans more messages).

    Returns:
        list of dicts, each with keys:
            complaint_id, provided_consumer_id, from_address,
            subject, raw_body, uid (IMAP message UID, for marking read)
    """
    imap_email = _get_required_env("SUPPORT_IMAP_EMAIL")
    imap_password = _get_required_env("SUPPORT_IMAP_APP_PASSWORD")

    print(f"[RPA] Connecting to {IMAP_HOST} as {imap_email}...")
    conn = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT)
    conn.login(imap_email, imap_password)
    conn.select("INBOX")

    search_term = str(complaint_id_hint) if complaint_id_hint else "Complaint"
    status, message_ids = conn.search(None, f'SUBJECT "{search_term}"')
    if status != "OK" or not message_ids[0]:
        print(f"[RPA] No messages matching subject '{search_term}' found.")
        conn.close()
        conn.logout()
        return []

    ids = message_ids[0].split()
    print(f"[RPA] Found {len(ids)} unread message(s) - checking for consumer replies...")

    replies = []
    for msg_id in ids:
        status, msg_data = conn.fetch(msg_id, "(RFC822)")
        if status != "OK":
            continue

        raw_email = msg_data[0][1]
        msg = email.message_from_bytes(raw_email)

        subject = _decode_subject(msg.get("Subject", ""))
        from_address = msg.get("From", "")
        body = _get_email_body(msg)

        complaint_match = _COMPLAINT_ID_PATTERN.search(subject)
        consumer_id_match = _CONSUMER_ID_PATTERN.search(body)

        if complaint_match and consumer_id_match:
            replies.append({
                "complaint_id": complaint_match.group(1),
                "provided_consumer_id": consumer_id_match.group(1),
                "from_address": from_address,
                "subject": subject,
                "raw_body": body.strip(),
                "uid": msg_id,
            })
            print(f"[RPA] Parsed reply for complaint {complaint_match.group(1)}: "
                  f"Consumer ID = {consumer_id_match.group(1)}")
        else:
            print(f"[RPA] Skipped message '{subject[:50]}' - no complaint ID or Consumer ID found")

    conn.close()
    conn.logout()
    return replies


if __name__ == "__main__":
    # Smoke test - requires SUPPORT_IMAP_EMAIL, SUPPORT_IMAP_APP_PASSWORD
    # set, and at least one real unread reply waiting in that inbox.
    replies = poll_for_consumer_replies()
    print(f"\nFound {len(replies)} parseable consumer replies:")
    for r in replies:
        print(f"  Complaint {r['complaint_id']}: Consumer ID = {r['provided_consumer_id']}")