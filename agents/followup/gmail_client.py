"""
Gmail API client for sending emails and detecting replies.

Handles OAuth, sending, reply detection, and draft creation.
"""

import base64
import os
from datetime import date, timedelta
from email.mime.text import MIMEText
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from config.settings import CREDENTIALS_PATH, TOKEN_PATH, GOOGLE_SCOPES, GMAIL_SENDER


def get_gmail_service():
    creds = _get_credentials()
    return build("gmail", "v1", credentials=creds)


def _get_credentials():
    creds = None
    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, GOOGLE_SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, GOOGLE_SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_PATH, "w") as f:
            f.write(creds.to_json())
    return creds


def send_email(
    to: str,
    subject: str,
    body: str,
    reply_to_thread_id: Optional[str] = None,
    bcc_self: bool = True,
) -> dict:
    """
    Send a plain-text email via Gmail API.

    Returns the sent message object with id and threadId.
    """
    service = get_gmail_service()

    message = MIMEText(body, "plain")
    message["to"] = to
    message["from"] = GMAIL_SENDER
    message["subject"] = subject
    if bcc_self:
        message["bcc"] = GMAIL_SENDER

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()

    body_data = {"raw": raw}
    if reply_to_thread_id:
        body_data["threadId"] = reply_to_thread_id

    sent = service.users().messages().send(
        userId="me",
        body=body_data,
    ).execute()

    return sent  # {"id": "...", "threadId": "...", "labelIds": [...]}


def create_draft(to: str, subject: str, body: str) -> str:
    """
    Create a Gmail draft instead of sending.
    Useful for human review before sending.

    Returns draft_id.
    """
    service = get_gmail_service()

    message = MIMEText(body, "plain")
    message["to"] = to
    message["from"] = GMAIL_SENDER
    message["subject"] = subject

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()

    draft = service.users().drafts().create(
        userId="me",
        body={"message": {"raw": raw}},
    ).execute()

    return draft["id"]


def check_replies(since_days: int = 1) -> list[dict]:
    """
    Check inbox for replies received in the last `since_days` days.

    Returns list of dicts: {thread_id, from, subject, snippet, date}
    """
    service = get_gmail_service()

    since_date = date.today() - timedelta(days=since_days)
    query = f"in:inbox after:{since_date.strftime('%Y/%m/%d')} -from:{GMAIL_SENDER}"

    result = service.users().messages().list(
        userId="me",
        q=query,
        maxResults=50,
    ).execute()

    messages = result.get("messages", [])
    replies = []

    for msg in messages:
        detail = service.users().messages().get(
            userId="me",
            id=msg["id"],
            format="metadata",
            metadataHeaders=["From", "Subject", "Date"],
        ).execute()

        headers = {h["name"]: h["value"] for h in detail.get("payload", {}).get("headers", [])}
        replies.append({
            "message_id": msg["id"],
            "thread_id": detail.get("threadId"),
            "from": headers.get("From", ""),
            "subject": headers.get("Subject", ""),
            "date": headers.get("Date", ""),
            "snippet": detail.get("snippet", ""),
        })

    return replies


def get_sent_emails(since_days: int = 7) -> list[dict]:
    """
    Get emails sent in the last N days.
    Used to reconcile CRM against actual sends.
    """
    service = get_gmail_service()

    since_date = date.today() - timedelta(days=since_days)
    query = f"in:sent after:{since_date.strftime('%Y/%m/%d')}"

    result = service.users().messages().list(
        userId="me",
        q=query,
        maxResults=100,
    ).execute()

    messages = result.get("messages", [])
    sent = []

    for msg in messages:
        detail = service.users().messages().get(
            userId="me",
            id=msg["id"],
            format="metadata",
            metadataHeaders=["To", "Subject", "Date"],
        ).execute()

        headers = {h["name"]: h["value"] for h in detail.get("payload", {}).get("headers", [])}
        sent.append({
            "message_id": msg["id"],
            "thread_id": detail.get("threadId"),
            "to": headers.get("To", ""),
            "subject": headers.get("Subject", ""),
            "date": headers.get("Date", ""),
        })

    return sent
