#!/usr/bin/env python3
"""
seed_crm.py — One-time setup script to push initial leads into Google Sheets.

Usage:
  # Push an Apollo CSV export as SME leads:
  python scripts/seed_crm.py data/leads_raw/sme_founders.csv sme

  # Push a LinkedIn/Babson export as bank leads:
  python scripts/seed_crm.py data/leads_raw/babson_bankers.csv bank linkedin

  # Set up Google Sheet headers (run this FIRST, before adding any leads):
  python scripts/seed_crm.py --setup-headers

  # Add a single lead manually (interactive):
  python scripts/seed_crm.py --manual
"""

import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import validate_config
from crm import sheets
from crm.models import Lead
from agents.lead_gen.apollo_client import parse_csv_export, parse_linkedin_csv
from agents.lead_gen.enricher import deduplicate_leads, sort_by_priority


def setup_headers():
    print("Setting up Google Sheet headers...")
    sheets.setup_sheet_headers()
    print("Done! All tabs have headers.")


def seed_from_csv(csv_path: str, lead_type: str, source_format: str = "apollo"):
    if not os.path.exists(csv_path):
        print(f"[ERROR] File not found: {csv_path}")
        return

    print(f"Parsing {csv_path} as {lead_type} leads (format: {source_format})...")

    if source_format == "linkedin":
        new_leads = parse_linkedin_csv(csv_path, lead_type=lead_type)
    else:
        new_leads = parse_csv_export(csv_path, lead_type=lead_type)

    print(f"  Parsed {len(new_leads)} leads from CSV.")

    # Load existing leads to deduplicate
    existing = sheets.get_leads(lead_type)
    unique_leads = deduplicate_leads(existing, new_leads)
    print(f"  {len(new_leads) - len(unique_leads)} duplicates removed.")
    print(f"  {len(unique_leads)} new leads to add.")

    if not unique_leads:
        print("  Nothing to add.")
        return

    # Sort by priority before adding
    unique_leads = sort_by_priority(unique_leads)

    # Preview top 5
    print(f"\n  Top leads by priority score:")
    for lead in unique_leads[:5]:
        print(f"    {lead.full_name} | {lead.title} @ {lead.company} | email: {lead.email or 'missing'}")

    confirm = input(f"\n  Add {len(unique_leads)} leads to Google Sheets? [y/n] ").strip().lower()
    if confirm not in ("y", "yes"):
        print("  Aborted.")
        return

    added = sheets.add_leads_bulk(unique_leads)
    print(f"\n  Done! {added} leads added to '{sheets.SHEET_SME if lead_type == 'sme' else sheets.SHEET_BANK}' tab.")


def add_manual_lead():
    """Interactive prompt to add a single lead."""
    print("\nAdd a manual lead:")
    lead_type = input("  Lead type (sme / bank): ").strip().lower()
    if lead_type not in ("sme", "bank"):
        print("  Invalid type.")
        return

    first = input("  First name: ").strip()
    last = input("  Last name: ").strip()
    company = input("  Company: ").strip()
    title = input("  Title: ").strip()
    email = input("  Email (press Enter to skip): ").strip()
    phone = input("  Phone (press Enter to skip): ").strip()
    linkedin = input("  LinkedIn URL (press Enter to skip): ").strip()
    hook = input("  Personalization hook (press Enter to skip): ").strip()

    bank_name = ""
    division = ""
    if lead_type == "bank":
        bank_name = company
        division = input("  Division (investment_banking / corporate_banking / etc): ").strip()

    lead = Lead(
        first_name=first,
        last_name=last,
        company=company,
        title=title,
        email=email,
        phone=phone,
        linkedin_url=linkedin,
        personalization_hook=hook,
        source="manual",
        lead_type=lead_type,
        bank_name=bank_name,
        division=division,
    )

    print(f"\n  Previewing lead: {lead.full_name} | {lead.title} @ {lead.company}")
    confirm = input("  Add to Google Sheets? [y/n] ").strip().lower()
    if confirm in ("y", "yes"):
        sheets.add_lead(lead)
        print(f"  Added {lead.full_name} to CRM.")
    else:
        print("  Aborted.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed the CRM with leads from CSV exports")
    parser.add_argument("csv_path", nargs="?", help="Path to CSV file")
    parser.add_argument("lead_type", nargs="?", choices=["sme", "bank"], help="Lead type")
    parser.add_argument("source_format", nargs="?", default="apollo",
                        choices=["apollo", "linkedin"], help="CSV format")
    parser.add_argument("--setup-headers", action="store_true", help="Write headers to all tabs")
    parser.add_argument("--manual", action="store_true", help="Add a single lead interactively")
    args = parser.parse_args()

    if not validate_config():
        sys.exit(1)

    if args.setup_headers:
        setup_headers()
    elif args.manual:
        add_manual_lead()
    elif args.csv_path and args.lead_type:
        seed_from_csv(args.csv_path, args.lead_type, args.source_format)
    else:
        parser.print_help()
