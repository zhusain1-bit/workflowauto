#!/usr/bin/env python3
"""
daily_run.py — THE MAIN ENTRY POINT. Run this every morning.

Usage:
  python scripts/daily_run.py                    # draft mode (default)
  python scripts/daily_run.py --mode draft       # generate drafts, review each before sending
  python scripts/daily_run.py --mode auto        # send without confirmation (Month 2+)
  python scripts/daily_run.py --mode jobs        # only run job search agent
  python scripts/daily_run.py --mode leads       # only show lead pipeline status
  python scripts/daily_run.py --dry-run          # generate drafts, print only, no sends/writes

This script:
  1. Loads CRM state from Google Sheets
  2. Checks for replies since yesterday (updates statuses)
  3. Determines who needs outreach today
  4. Generates drafts with Claude
  5. In draft mode: shows each draft, prompts y/n/edit before sending
  6. Sends approved messages, logs touchpoints to CRM
  7. Runs job search agent, adds new postings
  8. Prints daily summary
"""

import argparse
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import date
from config.settings import validate_config
from crm import sheets
from crm.models import Touchpoint
from agents.followup import scheduler, message_generator, gmail_client


def run_daily(mode: str = "draft", dry_run: bool = False):
    print(f"\n{'='*60}")
    print(f"  ZH Financial Consulting — Daily Outreach Run")
    print(f"  {date.today().strftime('%A, %B %d, %Y')} | mode={mode}{' [DRY RUN]' if dry_run else ''}")
    print(f"{'='*60}\n")

    if not validate_config():
        print("[ERROR] Fix missing config keys above, then re-run.")
        return

    if mode == "jobs":
        _run_job_search(dry_run)
        return

    if mode == "leads":
        _show_pipeline_status()
        return

    # --- Step 1: Load CRM ---
    print("[1/6] Loading leads from Google Sheets...")
    sme_leads = sheets.get_leads("sme")
    bank_leads = sheets.get_leads("bank")
    all_leads = sme_leads + bank_leads
    print(f"      {len(sme_leads)} SME leads, {len(bank_leads)} bank leads loaded.\n")

    # --- Step 2: Check for replies ---
    print("[2/6] Checking for new replies since yesterday...")
    _check_and_update_replies(all_leads, dry_run)

    # --- Step 3: Determine today's outreach ---
    print("[3/6] Identifying leads needing outreach today...")
    leads_to_contact = scheduler.get_leads_needing_action(all_leads)
    print(f"      {len(leads_to_contact)} lead(s) queued for outreach.\n")

    if not leads_to_contact:
        print("  No outreach needed today. Check back tomorrow or add more leads.\n")
    else:
        # --- Step 4 + 5 + 6: Generate, review, send ---
        sent_count = 0
        skipped_count = 0

        for i, lead in enumerate(leads_to_contact, 1):
            print(f"[Lead {i}/{len(leads_to_contact)}] {lead.full_name} | {lead.company} | {lead.status} → {lead.next_action}")

            # Generate draft
            touchpoints = sheets.get_touchpoints_for_lead(lead.lead_id) if not dry_run else []
            is_initial = lead.next_action == "email_1"

            print("  Generating draft with Claude...")
            if is_initial:
                subject, body = message_generator.generate_initial_email(lead)
            else:
                subject, body = message_generator.generate_followup(lead, touchpoints)

            # Show draft
            print(f"\n  To: {lead.email}")
            print(f"  Subject: {subject}")
            print(f"  ---")
            print(f"  {body}")
            print(f"  ---\n")

            if dry_run:
                print("  [DRY RUN] Skipping send.\n")
                skipped_count += 1
                continue

            if mode == "draft":
                action = _prompt_send_decision(lead)
                if action == "skip":
                    skipped_count += 1
                    continue
                elif action == "edit":
                    subject, body = _manual_edit(subject, body)

            if not lead.email:
                print(f"  [SKIP] No email address for {lead.full_name}. Update CRM manually.\n")
                skipped_count += 1
                continue

            # Send
            try:
                result = gmail_client.send_email(lead.email, subject, body)
                print(f"  [SENT] Message ID: {result.get('id', 'unknown')}\n")
                sent_count += 1
            except Exception as e:
                print(f"  [ERROR] Failed to send: {e}\n")
                skipped_count += 1
                continue

            # Update CRM
            updated_lead = scheduler.mark_lead_contacted(lead)
            sheets.update_lead(updated_lead)

            touchpoint = Touchpoint(
                lead_id=lead.lead_id,
                channel="email",
                direction="outbound",
                subject=subject,
                body_preview=body[:200],
                outcome="sent",
            )
            sheets.add_touchpoint(touchpoint)

        print(f"\n[OUTREACH SUMMARY] {sent_count} sent, {skipped_count} skipped.\n")

    # --- Step 7: Job search ---
    if mode in ("draft", "auto"):
        _run_job_search(dry_run)

    # --- Step 8: Daily summary ---
    _print_summary(all_leads)


def _check_and_update_replies(all_leads: list, dry_run: bool):
    """Check Gmail for new replies and update CRM statuses."""
    try:
        replies = gmail_client.check_replies(since_days=1)
        if not replies:
            print("      No new replies.\n")
            return

        print(f"      Found {len(replies)} message(s) in inbox.\n")

        # Match replies to leads by email address
        lead_by_email = {}
        for lead in all_leads:
            if lead.email:
                lead_by_email[lead.email.lower()] = lead

        for reply in replies:
            from_email = _extract_email(reply.get("from", ""))
            if from_email in lead_by_email:
                lead = lead_by_email[from_email]
                if lead.status == "contacted":
                    print(f"      [REPLY DETECTED] {lead.full_name} ({lead.company}) replied!")
                    if not dry_run:
                        lead.status = "replied"
                        lead.next_action = "call"
                        sheets.update_lead(lead)
                        touchpoint = Touchpoint(
                            lead_id=lead.lead_id,
                            channel="email",
                            direction="inbound",
                            subject=reply.get("subject", ""),
                            body_preview=reply.get("snippet", "")[:200],
                            outcome="replied",
                        )
                        sheets.add_touchpoint(touchpoint)
    except Exception as e:
        print(f"      [WARNING] Could not check replies: {e}\n")


def _run_job_search(dry_run: bool):
    """Run the job search agent and add new postings to Sheets."""
    print("[JOB SEARCH] Scanning bank job boards...")
    try:
        from agents.job_search.scraper import scrape_all_banks
        from agents.job_search.filter import filter_relevant_jobs

        all_jobs = scrape_all_banks()
        relevant = filter_relevant_jobs(all_jobs)

        if not relevant:
            print("  No new relevant job postings found.\n")
            return

        print(f"  Found {len(relevant)} new relevant posting(s):")
        for job in relevant:
            print(f"  - {job.company}: {job.title}")
            print(f"    {job.url}")

        if not dry_run:
            added = sheets.add_jobs_bulk(relevant)
            print(f"  {added} new job(s) added to Jobs tab in Google Sheets.\n")
        else:
            print("  [DRY RUN] Not writing to Sheets.\n")

    except Exception as e:
        print(f"  [WARNING] Job search error: {e}\n")


def _show_pipeline_status():
    """Print a visual pipeline status."""
    sme_leads = sheets.get_leads("sme")
    bank_leads = sheets.get_leads("bank")

    for label, leads in [("SME Pipeline", sme_leads), ("Bank VP Pipeline", bank_leads)]:
        stats = scheduler.get_reply_summary(leads)
        print(f"\n  {label}:")
        print(f"    New:             {stats['new']}")
        print(f"    Contacted:       {stats['contacted']}")
        print(f"    Replied:         {stats['replied']}  ← ACTION NEEDED")
        print(f"    Call Scheduled:  {stats['call_scheduled']}")
        print(f"    Closed Won:      {stats['closed_won']}")
        print(f"    Total:           {stats['total_leads']}")


def _print_summary(all_leads: list):
    print("\n" + "="*60)
    print("  DAILY SUMMARY")
    print("="*60)
    _show_pipeline_status()
    print("\n  Next steps:")
    print("  - Respond to any replies in Gmail")
    print("  - Send 5 LinkedIn connection requests to bank VPs")
    print("  - Update CRM for any phone call outcomes")
    print(f"\n  Run again tonight for jobs: python scripts/daily_run.py --mode jobs\n")


def _prompt_send_decision(lead) -> str:
    """Interactive y/n/e/s prompt for draft review."""
    while True:
        choice = input(f"  Send to {lead.email}? [y=send / n=skip / e=edit / q=quit] ").strip().lower()
        if choice in ("y", "yes"):
            return "send"
        elif choice in ("n", "no", "s", "skip"):
            return "skip"
        elif choice in ("e", "edit"):
            return "edit"
        elif choice in ("q", "quit"):
            print("\nExiting. Progress saved.")
            sys.exit(0)
        else:
            print("  Enter y, n, e, or q.")


def _manual_edit(subject: str, body: str) -> tuple[str, str]:
    """Allow inline editing of subject and body."""
    print(f"\n  Current subject: {subject}")
    new_subject = input("  New subject (press Enter to keep): ").strip()
    if new_subject:
        subject = new_subject

    print(f"\n  Current body:\n  {body}\n")
    print("  Paste new body (type END on a new line when done, or press Enter to keep):")
    lines = []
    while True:
        line = input()
        if line == "END":
            break
        if line == "" and not lines:
            # Keep original
            return subject, body
        lines.append(line)

    if lines:
        body = "\n".join(lines)
    return subject, body


def _extract_email(from_header: str) -> str:
    """Extract bare email from 'Name <email>' format."""
    if "<" in from_header:
        return from_header.split("<")[1].rstrip(">").strip().lower()
    return from_header.strip().lower()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ZH Financial Consulting Daily Outreach Runner")
    parser.add_argument(
        "--mode",
        choices=["draft", "auto", "jobs", "leads"],
        default="draft",
        help="draft=review before send, auto=send all, jobs=job search only, leads=show pipeline",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate and print drafts only — no sends, no CRM writes",
    )
    args = parser.parse_args()
    run_daily(mode=args.mode, dry_run=args.dry_run)
