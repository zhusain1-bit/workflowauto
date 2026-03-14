"""
Outlook email client via Power Automate webhook.

Sends emails from your Babson Outlook account (zhusain1@babson.edu)
by POSTing to a Power Automate HTTP trigger flow.

No Azure app registration or MSAL required — just a Power Automate flow
connected to your Babson Outlook account.

Setup (one-time, ~10 minutes):
  1. Go to make.powerautomate.com → sign in with Babson account
  2. Create → Automated cloud flow → trigger: "When an HTTP request is received"
  3. Paste this JSON schema into the Request Body JSON Schema field:
     {
       "type": "object",
       "properties": {
         "to":      {"type": "string"},
         "subject": {"type": "string"},
         "body":    {"type": "string"},
         "bcc":     {"type": "string"}
       }
     }
  4. + New step → search "Send an email (V2)" → connect Babson Outlook
  5. Map fields:
       To:      @{triggerBody()?['to']}
       Subject: @{triggerBody()?['subject']}
       Body:    @{triggerBody()?['body']}
       BCC:     @{triggerBody()?['bcc']}
     Set "Is HTML" → No (plain text)
  6. Save → copy the HTTP POST URL → paste into .env as POWER_AUTOMATE_SEND_URL
"""

import requests
from datetime import date, timedelta
from typing import Optional

from config.settings import POWER_AUTOMATE_SEND_URL, BABSON_EMAIL, SPREADSHEET_ID
from config.settings import SHEET_TOUCHPOINTS


def send_email(
    to: str,
    subject: str,
    body: str,
    bcc_self: bool = True,
) -> dict:
    """
    Send a plain-text email via Power Automate → Babson Outlook.

    Returns {"status": "sent", "to": to} on success.
    Raises on HTTP error.
    """
    if not POWER_AUTOMATE_SEND_URL:
        raise ValueError(
            "POWER_AUTOMATE_SEND_URL not set in .env. "
            "See outlook_client.py docstring for setup instructions."
        )

    payload = {
        "to": to,
        "subject": subject,
        "body": body,
        "bcc": BABSON_EMAIL if bcc_self else "",
    }

    resp = requests.post(
        POWER_AUTOMATE_SEND_URL,
        json=payload,
        timeout=30,
    )

    # Power Automate returns 202 Accepted on success (not 200)
    if resp.status_code not in (200, 202):
        raise RuntimeError(
            f"Power Automate returned {resp.status_code}: {resp.text[:200]}"
        )

    return {"status": "sent", "to": to}


def check_replies(since_days: int = 1) -> list[dict]:
    """
    Check for replies by reading inbound touchpoints logged to Google Sheets
    by Power Automate Flow 2 (optional reply detector flow).

    If Flow 2 is not set up, returns empty list — replies must be checked manually
    in Babson Outlook and CRM updated by hand.

    Returns list of dicts: {lead_id, from, subject, snippet, timestamp}
    """
    try:
        from crm.sheets import get_sheets_service

        service = get_sheets_service()
        result = service.values().get(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_TOUCHPOINTS}!A2:H",
        ).execute()
        rows = result.get("values", [])

        since = date.today() - timedelta(days=since_days)
        replies = []

        for row in rows:
            if len(row) < 8:
                continue
            # direction is col index 3, outcome is col index 7, timestamp is col index 4
            direction = row[3] if len(row) > 3 else ""
            outcome = row[7] if len(row) > 7 else ""
            timestamp_str = row[4] if len(row) > 4 else ""

            if direction == "inbound" and outcome == "replied":
                # Check if within since_days
                try:
                    ts_date = date.fromisoformat(timestamp_str[:10])
                    if ts_date >= since:
                        replies.append({
                            "lead_id": row[1] if len(row) > 1 else "",
                            "subject": row[5] if len(row) > 5 else "",
                            "snippet": row[6] if len(row) > 6 else "",
                            "timestamp": timestamp_str,
                        })
                except (ValueError, IndexError):
                    continue

        return replies

    except Exception as e:
        # Flow 2 not set up or Sheets error — fail silently, manual review needed
        print(f"      [INFO] Auto reply detection unavailable: {e}")
        print(f"      Check Babson Outlook manually for replies.")
        return []


def send_test_email(to: str = None) -> bool:
    """
    Send a test email to verify Power Automate flow is working.
    Sends to BABSON_EMAIL by default.
    """
    target = to or BABSON_EMAIL
    if not target:
        print("[ERROR] Set BABSON_EMAIL in .env first.")
        return False

    try:
        send_email(
            to=target,
            subject="[Test] ZH Financial Outreach — Power Automate Working",
            body=(
                "This is a test email from your outreach automation system.\n\n"
                "If you received this in your Babson Outlook inbox, "
                "the Power Automate flow is configured correctly.\n\n"
                "— ZH Financial Consulting Outreach Bot"
            ),
            bcc_self=False,
        )
        print(f"  [PASS] Test email sent to {target} via Babson Outlook.")
        print(f"  Check your Babson Outlook inbox to confirm.")
        return True
    except Exception as e:
        print(f"  [FAIL] Power Automate error: {e}")
        print(f"  Make sure POWER_AUTOMATE_SEND_URL is set in .env")
        print(f"  and the Power Automate flow is saved and turned ON.")
        return False
