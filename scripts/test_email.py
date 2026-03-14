#!/usr/bin/env python3
"""
test_email.py — Validate your Gmail + Claude setup before going live.

Sends a test email to yourself, generates a sample draft with Claude,
and verifies Google Sheets connectivity.

Usage:
  python scripts/test_email.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import validate_config, GMAIL_SENDER, SPREADSHEET_ID
from crm.models import Lead


def test_gmail():
    print("\n[1/3] Testing Gmail API...")
    try:
        from agents.followup.gmail_client import send_email, check_replies
        result = send_email(
            to=GMAIL_SENDER,
            subject="[Test] ZH Financial Outreach System",
            body=(
                "This is a test email from your outreach automation system.\n\n"
                "If you received this, Gmail API is working correctly.\n\n"
                "— ZH Financial Consulting Outreach Bot"
            ),
            bcc_self=False,
        )
        print(f"  [PASS] Test email sent! Message ID: {result.get('id', 'unknown')}")
        print(f"  Check your inbox at {GMAIL_SENDER}")
    except Exception as e:
        print(f"  [FAIL] Gmail error: {e}")
        print("  Make sure credentials.json is in config/ and you've run OAuth once.")
        return False
    return True


def test_claude():
    print("\n[2/3] Testing Claude API (email draft generation)...")
    try:
        from agents.followup.message_generator import generate_initial_email

        sample_lead = Lead(
            first_name="Alex",
            last_name="Chen",
            company="Chen Accounting LLC",
            title="Owner",
            email="alex@chenaccounting.com",
            lead_type="sme",
            personalization_hook="Your firm has been expanding into small business advisory services",
        )

        subject, body = generate_initial_email(sample_lead)
        print(f"  [PASS] Claude generated a draft:")
        print(f"  Subject: {subject}")
        print(f"  ---")
        # Print first 200 chars
        print(f"  {body[:300]}...")
        print(f"  ---")
    except Exception as e:
        print(f"  [FAIL] Claude error: {e}")
        print("  Check your ANTHROPIC_API_KEY in .env")
        return False
    return True


def test_sheets():
    print("\n[3/3] Testing Google Sheets API...")
    try:
        from crm.sheets import get_leads
        leads = get_leads("sme")
        print(f"  [PASS] Connected to Google Sheets (Spreadsheet ID: {SPREADSHEET_ID[:20]}...)")
        print(f"  Found {len(leads)} SME leads in the sheet.")
    except Exception as e:
        print(f"  [FAIL] Sheets error: {e}")
        print("  Make sure your GOOGLE_SHEETS_SPREADSHEET_ID is correct in .env")
        print("  And run: python scripts/seed_crm.py --setup-headers")
        return False
    return True


if __name__ == "__main__":
    print("=" * 50)
    print("  ZH Financial Consulting — Setup Validation")
    print("=" * 50)

    if not validate_config():
        print("\n[ABORT] Fix missing config above first.")
        sys.exit(1)

    results = {
        "Gmail": test_gmail(),
        "Claude": test_claude(),
        "Sheets": test_sheets(),
    }

    print("\n" + "=" * 50)
    print("  RESULTS")
    print("=" * 50)
    all_pass = True
    for service, passed in results.items():
        status = "PASS" if passed else "FAIL"
        print(f"  {service:10} {status}")
        if not passed:
            all_pass = False

    if all_pass:
        print("\n  All systems ready. You can now run:")
        print("  python scripts/daily_run.py --dry-run")
    else:
        print("\n  Fix the failures above before running outreach.")
