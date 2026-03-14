"""
Claude API message generator for outreach emails.

All Claude API calls live here. Quality of prompts in config/prompts.py
directly determines whether emails get replies — iterate weekly.
"""

import json
import anthropic

from config.settings import ANTHROPIC_API_KEY, YOUR_NAME, YOUR_COMPANY, YOUR_SCHOOL
from config import prompts
from crm.models import Lead, Touchpoint

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

# Use Haiku for cost efficiency (~$0.001/email)
MODEL = "claude-haiku-4-5-20251001"
MAX_TOKENS = 512


def generate_initial_email(lead: Lead) -> tuple[str, str]:
    """
    Generate a personalized initial outreach email.

    Returns (subject, body) tuple.
    """
    if lead.lead_type == "sme":
        prompt_template = prompts.SME_EMAIL_1
        prompt = prompt_template.format(
            your_name=YOUR_NAME,
            your_company=YOUR_COMPANY,
            first_name=lead.first_name,
            last_name=lead.last_name,
            title=lead.title,
            company=lead.company,
            personalization_hook=lead.personalization_hook or f"your work at {lead.company}",
        )
    else:
        prompt_template = prompts.BANK_EMAIL_1
        is_alumni = "Yes, they are a Babson alum — mention this naturally." if "babson" in lead.notes.lower() else "No alumni connection."
        prompt = prompt_template.format(
            your_name=YOUR_NAME,
            your_school=YOUR_SCHOOL,
            first_name=lead.first_name,
            last_name=lead.last_name,
            title=lead.title,
            bank_name=lead.bank_name or lead.company,
            division=lead.division or "finance",
            personalization_hook=lead.personalization_hook or f"your work at {lead.bank_name or lead.company}",
            is_alumni_connection=is_alumni,
        )

    body = _call_claude(prompt)
    subject = generate_subject(body, lead.company, lead.first_name)
    return subject, body


def generate_followup(lead: Lead, touchpoints: list[Touchpoint]) -> tuple[str, str]:
    """
    Generate a follow-up email based on the sequence number.

    Sequence determined by counting previous outbound touchpoints.
    Returns (subject, body) tuple.
    """
    outbound_count = sum(1 for t in touchpoints if t.direction == "outbound")

    if lead.lead_type == "sme":
        if outbound_count == 1:
            prompt = prompts.SME_FOLLOWUP_1.format(
                your_name=YOUR_NAME,
                your_company=YOUR_COMPANY,
                first_name=lead.first_name,
                company=lead.company,
                days_since=lead.days_since_contact or 3,
                personalization_hook=lead.personalization_hook or f"your business at {lead.company}",
            )
        else:
            prompt = prompts.SME_FOLLOWUP_2.format(
                your_name=YOUR_NAME,
                your_company=YOUR_COMPANY,
                first_name=lead.first_name,
                company=lead.company,
                days_since=lead.days_since_contact or 7,
            )
    else:
        prompt = prompts.BANK_FOLLOWUP_1.format(
            your_name=YOUR_NAME,
            your_school=YOUR_SCHOOL,
            first_name=lead.first_name,
            bank_name=lead.bank_name or lead.company,
            division=lead.division or "finance",
            days_since=lead.days_since_contact or 4,
        )

    # Get previous subject from most recent outbound touchpoint
    prev_subject = ""
    for t in reversed(touchpoints):
        if t.direction == "outbound" and t.subject:
            prev_subject = t.subject
            break

    body = _call_claude(prompt)
    subject = f"Re: {prev_subject}" if prev_subject else generate_subject(body, lead.company, lead.first_name)
    return subject, body


def generate_subject(body: str, company: str, first_name: str = "") -> str:
    """
    Generate a subject line for an email body.
    Returns one subject line (picks the curiosity option by default).
    """
    prompt = prompts.SUBJECT_LINE.format(
        email_body=body,
        company=company,
        first_name=first_name,
    )
    raw = _call_claude(prompt)

    try:
        # Strip any markdown code fences if present
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        data = json.loads(raw)
        options = data.get("options", [])
        if options:
            return options[0]  # Return curiosity-based option; user can pick different one
    except (json.JSONDecodeError, KeyError):
        pass

    # Fallback
    return f"Quick question for {company}"


def generate_personalization_hook(lead: Lead, linkedin_summary: str = "", company_description: str = "") -> str:
    """
    Generate a personalization hook when you have name + company but no hook.
    Used during lead enrichment.
    """
    prompt = prompts.PERSONALIZATION_HOOK.format(
        first_name=lead.first_name,
        last_name=lead.last_name,
        title=lead.title,
        company=lead.company,
        linkedin_summary=linkedin_summary or "Not available",
        company_description=company_description or "Not available",
    )
    return _call_claude(prompt)


def _call_claude(prompt: str) -> str:
    """Single Claude API call. Returns response text."""
    message = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        messages=[{"role": "user", "content": prompt}],
    )
    return message.content[0].text.strip()
