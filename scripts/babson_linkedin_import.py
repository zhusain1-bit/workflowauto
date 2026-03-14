#!/usr/bin/env python3
"""
babson_linkedin_import.py — Import bank VP leads from Babson Alumni LinkedIn.

This is the PRIMARY source for bank VP leads (internship referrals).

## How to Export from Babson Alumni LinkedIn Directory

1. Go to: https://alumni.babson.edu/s/1689/babson/interior.aspx?sid=1689&gid=2&pgid=620
   OR: LinkedIn → My Network → Alumni → Babson College → filter by Industry: Banking

2. LinkedIn method (recommended — more data):
   a. Go to linkedin.com/school/babson-college/people/
   b. Filter: "Where they work" → type bank name (e.g. "Goldman Sachs")
   c. Also filter by: "What they studied" → Finance / Economics
   d. Scroll through results — LinkedIn shows up to 1000 alumni
   e. Copy names + titles manually, OR use the CSV export below

3. LinkedIn Connections export (if connected):
   a. linkedin.com → Settings → Data Privacy
   b. "Get a copy of your data" → select "Connections"
   c. Download CSV (arrives in 24 hours)
   d. Run: python scripts/babson_linkedin_import.py connections_export.csv

4. Manual entry (fastest for small batches):
   Run: python scripts/babson_linkedin_import.py --manual

## What to Look For

Target titles:
  - VP / Vice President (any division)
  - Director
  - Associate / Senior Associate
  - Investment Banking Analyst (2-4 years in = better contact)

Target banks (priority order):
  1. Bulge bracket: Goldman Sachs, JPMorgan, Morgan Stanley, BofA, Citi, Barclays
  2. Elite boutique: Lazard, Evercore, Moelis, Centerview, Rothschild
  3. Middle market: Piper Sandler, Raymond James, William Blair, Baird
  4. Regional banks with internship programs
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import argparse
from config.settings import validate_config
from crm import sheets
from crm.models import Lead
from agents.lead_gen.apollo_client import parse_linkedin_csv
from agents.lead_gen.enricher import deduplicate_leads, sort_by_priority

# Banks to prioritize when searching Babson alumni directory
PRIORITY_BANKS = [
    # Bulge bracket
    "Goldman Sachs", "JPMorgan", "JP Morgan", "Morgan Stanley",
    "Bank of America", "Citibank", "Citi", "Barclays", "Deutsche Bank", "UBS",
    # Elite boutique
    "Lazard", "Evercore", "Moelis", "Centerview", "Rothschild", "Perella Weinberg",
    # Middle market
    "Piper Sandler", "Raymond James", "William Blair", "Baird", "Stifel",
    "Jefferies", "Houlihan Lokey",
    # Other
    "Wells Fargo", "US Bank", "PNC", "Truist", "KeyBanc",
]

# LinkedIn alumni URL for quick access
BABSON_ALUMNI_LINKEDIN = "https://www.linkedin.com/school/babson-college/people/"

# Target titles for warm contacts
TARGET_TITLES = [
    "VP", "Vice President", "Director", "Managing Director",
    "Associate", "Senior Associate", "Analyst", "Investment Banking",
]


def import_from_csv(csv_path: str):
    """Import bank VP leads from a LinkedIn connections CSV export."""
    if not os.path.exists(csv_path):
        print(f"[ERROR] File not found: {csv_path}")
        return

    print(f"Parsing LinkedIn export: {csv_path}")
    new_leads = parse_linkedin_csv(csv_path, lead_type="bank")

    # Filter to likely bank VPs
    bank_leads = _filter_bank_contacts(new_leads)
    print(f"  {len(new_leads)} total contacts → {len(bank_leads)} bank contacts after filter")

    # Deduplicate against existing CRM
    existing = sheets.get_leads("bank")
    unique = deduplicate_leads(existing, bank_leads)
    print(f"  {len(bank_leads) - len(unique)} duplicates removed")
    print(f"  {len(unique)} new leads to import")

    if not unique:
        print("  Nothing to add.")
        return

    unique = sort_by_priority(unique)

    print(f"\n  Top bank VP leads (by priority):")
    for lead in unique[:10]:
        alumni_flag = " [BABSON ALUM]" if "babson" in lead.notes.lower() else ""
        print(f"    {lead.full_name} | {lead.title} @ {lead.bank_name or lead.company}{alumni_flag}")

    confirm = input(f"\n  Import {len(unique)} leads to Bank_Leads tab? [y/n] ").strip().lower()
    if confirm not in ("y", "yes"):
        print("  Aborted.")
        return

    added = sheets.add_leads_bulk(unique)
    print(f"  Done! {added} bank VP leads added to CRM.")


def add_manual_bank_lead():
    """Add a single bank VP lead interactively."""
    print("\nAdd a Babson alumni bank VP lead:")
    first = input("  First name: ").strip()
    last = input("  Last name: ").strip()
    bank = input("  Bank name: ").strip()
    title = input("  Title: ").strip()
    division = input("  Division (investment_banking / corporate_banking / wealth_management / etc): ").strip()
    email = input("  Email (press Enter to skip): ").strip()
    linkedin = input("  LinkedIn URL (press Enter to skip): ").strip()
    is_alum = input("  Is this person a Babson alum? [y/n]: ").strip().lower()
    hook = input("  Personalization hook (press Enter to skip): ").strip()

    notes = "Babson alum — use alumni connection in outreach" if is_alum in ("y", "yes") else ""

    lead = Lead(
        first_name=first,
        last_name=last,
        company=bank,
        title=title,
        email=email,
        linkedin_url=linkedin,
        source="linkedin_babson" if is_alum in ("y", "yes") else "linkedin",
        lead_type="bank",
        bank_name=bank,
        division=division,
        notes=notes,
        personalization_hook=hook,
    )

    print(f"\n  Preview: {lead.full_name} | {lead.title} @ {lead.bank_name}")
    if notes:
        print(f"  Note: {notes}")
    confirm = input("  Add to Google Sheets? [y/n] ").strip().lower()
    if confirm in ("y", "yes"):
        sheets.add_lead(lead)
        print(f"  Added {lead.full_name} to Bank_Leads CRM.")
    else:
        print("  Aborted.")


def show_search_guide():
    """Print the step-by-step Babson LinkedIn search guide."""
    print("""
╔══════════════════════════════════════════════════════════════╗
║   HOW TO FIND BABSON BANK VP CONTACTS ON LINKEDIN           ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  Method 1: Babson Alumni Page (best for free plan)          ║
║  ─────────────────────────────────────────────────────────  ║
║  1. Go to: linkedin.com/school/babson-college/people/       ║
║  2. Filter "Where they work" → type bank name               ║
║     (try each bank in priority list below)                  ║
║  3. Filter "What they do" → Finance / Banking               ║
║  4. Note: name, title, bank → add manually with --manual    ║
║                                                              ║
║  Method 2: Your Connections CSV (if you have bank contacts) ║
║  ─────────────────────────────────────────────────────────  ║
║  1. linkedin.com → Settings → Data Privacy                  ║
║  2. "Get a copy of your data" → Connections                 ║
║  3. Request download (arrives via email in ~24h)            ║
║  4. python scripts/babson_linkedin_import.py connections.csv║
║                                                              ║
║  Method 3: Babson Alumni Directory                          ║
║  ─────────────────────────────────────────────────────────  ║
║  1. alumni.babson.edu → Alumni Directory                    ║
║  2. Search by industry: Financial Services / Banking        ║
║  3. Export or manually add via --manual                     ║
║                                                              ║
╠══════════════════════════════════════════════════════════════╣
║  PRIORITY BANK LIST (search these in order)                 ║
╠══════════════════════════════════════════════════════════════╣
""")
    for i, bank in enumerate(PRIORITY_BANKS, 1):
        print(f"║  {i:2}. {bank:<54} ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    print(f"\n  LinkedIn URL: {BABSON_ALUMNI_LINKEDIN}")
    print(f"\n  Goal: Find 5-10 contacts per bank. Aim for 100 total bank leads this week.")
    print(f"  Then run: python scripts/daily_run.py → 20 personalized emails/day auto-generated.\n")


def _filter_bank_contacts(leads: list[Lead]) -> list[Lead]:
    """Filter a list of leads to likely bank contacts."""
    filtered = []
    for lead in leads:
        company_lower = (lead.company or "").lower()
        title_lower = (lead.title or "").lower()

        # Must work at a bank or have a banking title
        is_bank = any(b.lower() in company_lower for b in PRIORITY_BANKS)
        has_banking_title = any(t.lower() in title_lower for t in [
            "banker", "banking", "finance", "capital markets", "investment",
            "equity", "credit", "analyst", "associate", "vp", "vice president",
            "director", "managing director",
        ])

        if is_bank or has_banking_title:
            filtered.append(lead)

    return filtered


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Import Babson alumni bank VP leads from LinkedIn"
    )
    parser.add_argument("csv_path", nargs="?", help="Path to LinkedIn connections CSV")
    parser.add_argument("--manual", action="store_true", help="Add a lead manually (interactive)")
    parser.add_argument("--guide", action="store_true", help="Show the LinkedIn search guide")
    args = parser.parse_args()

    if args.guide or (not args.csv_path and not args.manual):
        show_search_guide()
    elif args.manual:
        if validate_config():
            add_manual_bank_lead()
    elif args.csv_path:
        if validate_config():
            import_from_csv(args.csv_path)
