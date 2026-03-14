#!/usr/bin/env python3
"""
test_email.py — Validate your Power Automate + Claude + Sheets setup.

Sends a test email to your Babson Outlook, generates a sample draft with Claude,
and verifies Google Sheets connectivity.

Usage:
  python scripts/test_email.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import validate_config, BABSON_EMAIL, SPREADSHEET_ID


def test_power_automate():
    print("\n[1/3] Testing Power Automate → Babson Outlook...")
    try:
        from agents.followup.outlook_client import send_test_email
        result = send_test_email(to=BABSON_EMAIL)
        return result
    except Exception as e:
        print(f"  [FAIL] Error: {e}")
        return False


def test_claude():
    print("\n[2/3] Testing Claude API (email draft generation)...")
    try:
        from agents.followup.message_generator import generate_initial_email
        from crm.models import Lead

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
        print(f"  {body[:300]}...")
        print(f"  ---")
        return True
    except Exception as e:
        print(f"  [FAIL] Claude error: {e}")
        print("  Check your ANTHROPIC_API_KEY in .env")
        return False


def test_sheets():
    print("\n[3/3] Testing Google Sheets API...")
    try:
        from crm.sheets import get_leads
        leads = get_leads("sme")
        print(f"  [PASS] Connected to Google Sheets!")
        print(f"  Spreadsheet ID: {SPREADSHEET_ID[:20]}...")
        print(f"  Found {len(leads)} SME leads in the sheet.")
        if len(leads) == 0:
            print(f"  (Sheet is empty — run: python scripts/seed_crm.py --setup-headers)")
        return True
    except Exception as e:
        print(f"  [FAIL] Sheets error: {e}")
        print("  Make sure:")
        print("  1. GOOGLE_SHEETS_SPREADSHEET_ID is set in .env")
        print("  2. credentials.json is in config/ folder")
        print("  3. Run: python scripts/seed_crm.py --setup-headers")
        return False


if __name__ == "__main__":
    print("=" * 55)
    print("  ZH Financial Consulting — Setup Validation")
    print("=" * 55)

    if not validate_config():
        print("\n[ABORT] Fix missing config above first.")
        sys.exit(1)

    results = {
        "Power Automate (Outlook)": test_power_automate(),
        "Claude API": test_claude(),
        "Google Sheets": test_sheets(),
    }

    print("\n" + "=" * 55)
    print("  RESULTS")
    print("=" * 55)
    all_pass = True
    for service, passed in results.items():
        status = "PASS" if passed else "FAIL"
        print(f"  {service:<28} {status}")
        if not passed:
            all_pass = False

    if all_pass:
        print("\n  All systems ready. Next step:")
        print("  python scripts/seed_crm.py --setup-headers")
        print("  Then add leads and run:")
        print("  python scripts/daily_run.py --dry-run")
    else:
        print("\n  Fix the failures above before running outreach.")
        if not results["Power Automate (Outlook)"]:
            print("\n  Power Automate setup guide:")
            print("  1. make.powerautomate.com → sign in with Babson account")
            print("  2. Create flow → HTTP trigger → Send an email (V2)")
            print("  3. See agents/followup/outlook_client.py for full instructions")
