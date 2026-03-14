"""
Follow-up scheduler — decides who gets outreach today.

Rules:
- status=new, next_action=email_1 → send email_1
- status=contacted, last_contact >= 3 days, no reply → send follow_up_1
- status=contacted, last_contact >= 5 days after follow_up_1 → send follow_up_2
- status=replied → flag for manual review (call scheduling)
- Max MAX_EMAILS_PER_DAY total outbound per day
"""

from datetime import date
from crm.models import Lead
from config.settings import FOLLOWUP_1_DELAY, FOLLOWUP_2_DELAY, MAX_EMAILS_PER_DAY


def get_leads_needing_action(leads: list[Lead]) -> list[Lead]:
    """
    Returns leads that need an email touchpoint today, in priority order.

    Priority: replies pending > new leads > overdue follow-ups
    """
    needs_email_1 = []
    needs_followup_1 = []
    needs_followup_2 = []
    needs_manual_review = []

    for lead in leads:
        if lead.status in ("call_scheduled", "closed_won", "closed_lost", "done"):
            continue

        if lead.status == "replied":
            needs_manual_review.append(lead)
            continue

        days = lead.days_since_contact

        if lead.status == "new" and lead.next_action == "email_1":
            needs_email_1.append(lead)

        elif lead.status == "contacted":
            if lead.next_action == "email_1":
                # Never sent, treat as new
                needs_email_1.append(lead)
            elif lead.next_action == "follow_up_1" and days is not None and days >= FOLLOWUP_1_DELAY:
                needs_followup_1.append(lead)
            elif lead.next_action == "follow_up_2" and days is not None and days >= FOLLOWUP_2_DELAY:
                needs_followup_2.append(lead)

    # Print manual review items (no action taken by system)
    if needs_manual_review:
        print(f"\n[MANUAL REVIEW NEEDED] {len(needs_manual_review)} lead(s) replied:")
        for lead in needs_manual_review:
            print(f"  - {lead.full_name} ({lead.company}) — schedule a call!")

    # Combine in priority order, respect daily limit
    all_actionable = needs_email_1 + needs_followup_1 + needs_followup_2
    return all_actionable[:MAX_EMAILS_PER_DAY]


def determine_next_action(lead: Lead) -> str:
    """
    After a touchpoint is sent, determine what the next action should be.
    Updates the lead's next_action field.
    """
    current = lead.next_action
    if current == "email_1":
        return "follow_up_1"
    elif current == "follow_up_1":
        return "follow_up_2"
    elif current == "follow_up_2":
        return "done"
    return "done"


def mark_lead_contacted(lead: Lead) -> Lead:
    """Update lead status and dates after a touchpoint is sent."""
    lead.status = "contacted"
    lead.last_contact_date = date.today().isoformat()
    lead.next_action = determine_next_action(lead)
    return lead


def get_reply_summary(leads: list[Lead]) -> dict:
    """Return summary stats for the daily digest."""
    total = len(leads)
    by_status = {}
    for lead in leads:
        by_status[lead.status] = by_status.get(lead.status, 0) + 1

    return {
        "total_leads": total,
        "new": by_status.get("new", 0),
        "contacted": by_status.get("contacted", 0),
        "replied": by_status.get("replied", 0),
        "call_scheduled": by_status.get("call_scheduled", 0),
        "closed_won": by_status.get("closed_won", 0),
    }
