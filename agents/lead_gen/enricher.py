"""
Lead enrichment and deduplication.

Combines multiple sources (Apollo, LinkedIn, Babson) and:
- Deduplicates on email → then on (first_name, last_name, company)
- Scores leads by priority
- Optionally enriches via Apollo API (costs credits — use sparingly)
"""

from crm.models import Lead
from agents.lead_gen.apollo_client import enrich_person


def deduplicate_leads(existing: list[Lead], new_leads: list[Lead]) -> list[Lead]:
    """
    Remove leads from new_leads that already exist in existing.

    Dedup logic:
    1. Exact email match
    2. Same (normalized first_name, last_name, company)
    """
    seen_emails = {l.email.lower() for l in existing if l.email}
    seen_names = {
        (_norm(l.first_name), _norm(l.last_name), _norm(l.company))
        for l in existing
    }

    unique = []
    for lead in new_leads:
        if lead.email and lead.email.lower() in seen_emails:
            continue
        key = (_norm(lead.first_name), _norm(lead.last_name), _norm(lead.company))
        if key in seen_names:
            continue
        unique.append(lead)
        # Add to seen sets to catch dupes within new_leads too
        if lead.email:
            seen_emails.add(lead.email.lower())
        seen_names.add(key)

    return unique


def score_lead(lead: Lead) -> int:
    """
    Score lead priority 0-100.
    Higher = contact sooner.
    """
    score = 50  # baseline

    if lead.lead_type == "sme":
        if lead.email:
            score += 20
        if lead.personalization_hook:
            score += 15
        if lead.phone:
            score += 5
        # Boost solo founders/owners
        title_lower = lead.title.lower()
        if any(w in title_lower for w in ["founder", "owner", "ceo", "president"]):
            score += 10
        # Penalize if no email and no phone
        if not lead.email and not lead.phone:
            score -= 30

    elif lead.lead_type == "bank":
        if "babson" in lead.notes.lower():
            score += 25  # Alumni connection = much warmer
        if lead.email or lead.linkedin_url:
            score += 15
        if lead.personalization_hook:
            score += 10
        # Boost target divisions
        if lead.division in ("investment_banking", "corporate_banking"):
            score += 10
        # Boost senior contacts
        title_lower = lead.title.lower()
        if "vp" in title_lower or "vice president" in title_lower:
            score += 10
        elif "director" in title_lower or "managing director" in title_lower:
            score += 5

    return min(100, max(0, score))


def enrich_missing_emails(leads: list[Lead], max_enrichments: int = 10) -> list[Lead]:
    """
    For leads without email, attempt Apollo enrichment.
    Limited to max_enrichments to conserve free credits.

    Returns the leads list with emails filled in where found.
    """
    enriched_count = 0
    for lead in leads:
        if lead.email:
            continue
        if enriched_count >= max_enrichments:
            print(f"  [ENRICHMENT] Hit limit of {max_enrichments}. Remaining leads unenriched.")
            break

        try:
            data = enrich_person(lead.first_name, lead.last_name, lead.company)
            if data.get("email"):
                lead.email = data["email"]
                enriched_count += 1
                print(f"  [ENRICHED] {lead.full_name} → {lead.email}")
            if data.get("phone") and not lead.phone:
                lead.phone = data["phone"]
            if data.get("linkedin_url") and not lead.linkedin_url:
                lead.linkedin_url = data["linkedin_url"]
        except Exception as e:
            print(f"  [ENRICHMENT ERROR] {lead.full_name}: {e}")

    return leads


def sort_by_priority(leads: list[Lead]) -> list[Lead]:
    """Return leads sorted by score descending."""
    return sorted(leads, key=score_lead, reverse=True)


def _norm(s: str) -> str:
    return s.strip().lower() if s else ""
