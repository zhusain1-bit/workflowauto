"""
Apollo.io API wrapper and CSV parser for lead generation.

Free plan: 50 email enrichments/month, limited search results.
Strategy:
  - Week 1-2: Export CSV from Apollo.io browser UI, parse with parse_csv_export()
  - Week 3+: Use API calls via search_people() and enrich_person()
"""

import csv
import json
import uuid
import requests
from typing import Optional

from config.settings import APOLLO_API_KEY
from crm.models import Lead

APOLLO_BASE = "https://api.apollo.io/v1"


# ---------------------------------------------------------------------------
# API calls (Week 3+)
# ---------------------------------------------------------------------------

def search_people(
    titles: list[str],
    industries: list[str],
    location: str = "United States",
    employee_range: tuple = (1, 200),
    page: int = 1,
    per_page: int = 25,
) -> list[dict]:
    """
    Search Apollo for people matching criteria.
    Returns raw Apollo person objects.

    Free plan: limited results; use CSV export for bulk.
    """
    url = f"{APOLLO_BASE}/mixed_people/search"
    headers = {
        "Content-Type": "application/json",
        "X-Api-Key": APOLLO_API_KEY,
    }
    payload = {
        "person_titles": titles,
        "organization_industry_tag_ids": [],
        "person_locations": [location],
        "organization_num_employees_ranges": [f"{employee_range[0]},{employee_range[1]}"],
        "page": page,
        "per_page": per_page,
    }

    resp = requests.post(url, headers=headers, json=payload, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    return data.get("people", [])


def enrich_person(
    first_name: str,
    last_name: str,
    company: str,
) -> dict:
    """
    Enrich a person record — get email, phone, LinkedIn URL.
    Costs 1 enrichment credit.

    Returns dict with: email, phone_numbers, linkedin_url
    """
    url = f"{APOLLO_BASE}/people/match"
    headers = {
        "Content-Type": "application/json",
        "X-Api-Key": APOLLO_API_KEY,
    }
    payload = {
        "first_name": first_name,
        "last_name": last_name,
        "organization_name": company,
        "reveal_personal_emails": False,
    }

    resp = requests.post(url, headers=headers, json=payload, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    person = data.get("person", {})

    return {
        "email": person.get("email", ""),
        "phone": (person.get("phone_numbers") or [{}])[0].get("raw_number", ""),
        "linkedin_url": person.get("linkedin_url", ""),
    }


def parse_apollo_person(raw: dict, lead_type: str = "sme") -> Lead:
    """Map an Apollo API person object to a Lead dataclass."""
    org = raw.get("organization", {}) or {}
    return Lead(
        lead_id=str(uuid.uuid4())[:8],
        first_name=raw.get("first_name", ""),
        last_name=raw.get("last_name", ""),
        company=org.get("name", raw.get("organization_name", "")),
        title=raw.get("title", ""),
        email=raw.get("email", ""),
        phone=(raw.get("phone_numbers") or [{}])[0].get("raw_number", ""),
        linkedin_url=raw.get("linkedin_url", ""),
        source="apollo",
        lead_type=lead_type,
    )


# ---------------------------------------------------------------------------
# CSV export parser (Week 1-2: manual Apollo export → paste into leads_raw/)
# ---------------------------------------------------------------------------

# Apollo CSV column headers (as of 2026)
APOLLO_CSV_COLUMNS = {
    "first_name": ["First Name"],
    "last_name": ["Last Name"],
    "title": ["Title", "Job Title"],
    "company": ["Company", "Organization Name"],
    "email": ["Email", "Work Email"],
    "linkedin_url": ["LinkedIn URL", "Person Linkedin Url"],
    "phone": ["Phone", "Work Direct Phone", "Mobile Phone"],
}


def parse_csv_export(csv_path: str, lead_type: str = "sme") -> list[Lead]:
    """
    Parse an Apollo.io CSV export file into Lead objects.

    How to export from Apollo:
    1. Go to People search in Apollo.io
    2. Filter by your criteria
    3. Select all → Export → CSV
    4. Save to data/leads_raw/
    5. Run: python scripts/seed_crm.py data/leads_raw/your_file.csv sme
    """
    leads = []

    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []

        # Build column map: canonical name → actual CSV header
        col_map = {}
        for canonical, variants in APOLLO_CSV_COLUMNS.items():
            for variant in variants:
                if variant in headers:
                    col_map[canonical] = variant
                    break

        for row in reader:
            first = row.get(col_map.get("first_name", ""), "").strip()
            last = row.get(col_map.get("last_name", ""), "").strip()
            company = row.get(col_map.get("company", ""), "").strip()

            if not first or not last or not company:
                continue

            lead = Lead(
                first_name=first,
                last_name=last,
                company=company,
                title=row.get(col_map.get("title", ""), "").strip(),
                email=row.get(col_map.get("email", ""), "").strip(),
                phone=row.get(col_map.get("phone", ""), "").strip(),
                linkedin_url=row.get(col_map.get("linkedin_url", ""), "").strip(),
                source="apollo",
                lead_type=lead_type,
            )

            # For bank leads, try to extract bank name from company
            if lead_type == "bank":
                lead.bank_name = company
                lead.division = _infer_division(lead.title)

            leads.append(lead)

    return leads


def parse_linkedin_csv(csv_path: str, lead_type: str = "bank") -> list[Lead]:
    """
    Parse a LinkedIn Connections CSV export or Alumni Directory CSV.

    LinkedIn exports at: Settings → Data Privacy → Get a copy of your data
    Alumni CSV: manually export from Babson Alumni directory.
    """
    leads = []

    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)

        for row in reader:
            # LinkedIn connections format
            first = (row.get("First Name", "") or row.get("FirstName", "")).strip()
            last = (row.get("Last Name", "") or row.get("LastName", "")).strip()
            company = (row.get("Company", "") or row.get("Organization", "")).strip()
            title = (row.get("Position", "") or row.get("Title", "")).strip()
            email = row.get("Email Address", "").strip()

            if not first or not last:
                continue

            lead = Lead(
                first_name=first,
                last_name=last,
                company=company,
                title=title,
                email=email,
                source="linkedin_babson" if "babson" in csv_path.lower() else "linkedin",
                lead_type=lead_type,
            )

            if lead_type == "bank":
                lead.bank_name = company
                lead.division = _infer_division(title)
                # Mark alumni connection for personalization
                if "babson" in csv_path.lower():
                    lead.notes = "Babson alum — use alumni connection in outreach"

            leads.append(lead)

    return leads


def _infer_division(title: str) -> str:
    """Infer bank division from job title."""
    title_lower = title.lower()
    if any(w in title_lower for w in ["investment banking", "ibd", "m&a", "mergers"]):
        return "investment_banking"
    elif any(w in title_lower for w in ["corporate banking", "commercial"]):
        return "corporate_banking"
    elif any(w in title_lower for w in ["asset management", "wealth", "private banking"]):
        return "wealth_management"
    elif any(w in title_lower for w in ["risk", "compliance", "regulatory"]):
        return "risk_compliance"
    elif any(w in title_lower for w in ["technology", "fintech", "data", "engineer"]):
        return "technology"
    return "general"
