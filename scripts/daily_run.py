#!/usr/bin/env python3
"""
daily_run.py — THE MAIN ENTRY POINT. Run this every morning.

Daily targets:
  - 20 personalized SME emails (AI consulting prospects)
  - 20 personalized bank VP emails (internship referrals)
  - 20 phone numbers exported for manual cold calling (SME only)
  - Follow-ups sent automatically for existing contacts

Usage:
  python scripts/daily_run.py                    # draft mode (default)
  python scripts/daily_run.py --mode draft       # review each email before sending
  python scripts/daily_run.py --mode auto        # send without confirmation (Month 2+)
  python scripts/daily_run.py --mode jobs        # only run job search agent
  python scripts/daily_run.py --mode leads       # show pipeline status
  python scripts/daily_run.py --mode calls       # export today's cold call list
  python scripts/daily_run.py --dry-run          # print drafts only, no sends/writes

This script:
  1. Loads CRM state from Google Sheets
  2. Checks for replies (updates statuses)
  3. Queues 20 SME + 20 bank VP emails (new leads + follow-ups)
  4. Generates personalized drafts with Claude
  5. Draft mode: shows each draft, prompts y/n/edit before sending
  6. Sends approved emails, logs touchpoints to CRM
  7. Exports 20 phone numbers for manual cold calling
  8. Runs job search agent
  9. Prints daily summary
"""

import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import date
from config.settings import (
    validate_config,
    MAX_SME_EMAILS_PER_DAY,
    MAX_BANK_EMAILS_PER_DAY,
    MAX_COLD_CALL_NUMBERS_PER_DAY,
)
from crm import sheets
from crm.models import Lead, Touchpoint
from agents.followup import scheduler, message_generator
from agents.followup import outlook_client as email_client


def run_daily(mode: str = "draft", dry_run: bool = False):
    print(f"\n{'='*60}")
    print(f"  ZH Financial Consulting — Daily Outreach Run")
    print(f"  {date.today().strftime('%A, %B %d, %Y')} | mode={mode}{' [DRY RUN]' if dry_run else ''}")
    print(f"  Targets: {MAX_SME_EMAILS_PER_DAY} SME emails + {MAX_BANK_EMAILS_PER_DAY} bank VP emails + {MAX_COLD_CALL_NUMBERS_PER_DAY} call numbers")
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

    if mode == "calls":
        _export_call_list(dry_run)
        return

    # --- Step 1: Load CRM ---
    print("[1/7] Loading leads from Google Sheets...")
    sme_leads = sheets.get_leads("sme")
    bank_leads = sheets.get_leads("bank")
    print(f"      {len(sme_leads)} SME leads, {len(bank_leads)} bank leads loaded.\n")

    # --- Step 2: Check for replies ---
    print("[2/7] Checking for new replies since yesterday...")
    _check_and_update_replies(sme_leads + bank_leads, dry_run)

    # --- Step 3: Queue today's emails ---
    print("[3/7] Queuing today's outreach...")
    sme_queue = scheduler.get_leads_needing_action(sme_leads)[:MAX_SME_EMAILS_PER_DAY]
    bank_queue = scheduler.get_leads_needing_action(bank_leads)[:MAX_BANK_EMAILS_PER_DAY]
    print(f"      SME queue: {len(sme_queue)}/{MAX_SME_EMAILS_PER_DAY} | Bank queue: {len(bank_queue)}/{MAX_BANK_EMAILS_PER_DAY}\n")

    if not sme_queue and not bank_queue:
        print("  No outreach queued. Add more leads or check CRM statuses.")
    else:
        # --- Steps 4-6: Generate, review, send ---
        sme_sent = _process_queue(sme_queue, "SME", mode, dry_run)
        bank_sent = _process_queue(bank_queue, "BANK VP", mode, dry_run)
        print(f"\n[EMAIL SUMMARY] SME: {sme_sent} sent | Bank: {bank_sent} sent\n")

    # --- Step 7: Export cold call list ---
    print("[7/7] Exporting cold call list...")
    _export_call_list(dry_run, sme_leads)

    # --- Job search ---
    if mode in ("draft", "auto"):
        _run_job_search(dry_run)

    # --- Daily summary ---
    _print_summary(sme_leads, bank_leads)


def _process_queue(leads: list, label: str, mode: str, dry_run: bool) -> int:
    """Generate, review, and send emails for a queue of leads. Returns sent count."""
    if not leads:
        return 0

    print(f"\n--- {label} OUTREACH ({len(leads)} leads) ---")
    sent_count = 0
    skipped_count = 0

    for i, lead in enumerate(leads, 1):
        print(f"\n[{label} {i}/{len(leads)}] {lead.full_name} | {lead.company} | {lead.status} → {lead.next_action}")

        if not lead.email:
            print(f"  [SKIP] No email address. Update CRM or enrich with Apollo.")
            skipped_count += 1
            continue

        # Generate draft
        touchpoints = sheets.get_touchpoints_for_lead(lead.lead_id) if not dry_run else []
        is_initial = lead.next_action == "email_1"

        print("  Generating with Claude...")
        try:
            if is_initial:
                subject, body = message_generator.generate_initial_email(lead)
            else:
                subject, body = message_generator.generate_followup(lead, touchpoints)
        except Exception as e:
            print(f"  [ERROR] Claude generation failed: {e}")
            skipped_count += 1
            continue

        # Display draft
        print(f"\n  To:      {lead.email}")
        print(f"  Subject: {subject}")
        print(f"  {'─'*50}")
        print(f"  {body}")
        print(f"  {'─'*50}\n")

        if dry_run:
            print("  [DRY RUN] Not sending.")
            skipped_count += 1
            continue

        if mode == "draft":
            action = _prompt_send_decision(lead)
            if action == "skip":
                skipped_count += 1
                continue
            elif action == "edit":
                subject, body = _manual_edit(subject, body)

        # Send
        try:
            result = email_client.send_email(lead.email, subject, body)
            print(f"  [SENT] {result.get('id', 'ok')}")
            sent_count += 1
        except Exception as e:
            print(f"  [ERROR] Send failed: {e}")
            skipped_count += 1
            continue

        # Update CRM
        updated = scheduler.mark_lead_contacted(lead)
        sheets.update_lead(updated)
        sheets.add_touchpoint(Touchpoint(
            lead_id=lead.lead_id,
            channel="email",
            direction="outbound",
            subject=subject,
            body_preview=body[:200],
            outcome="sent",
        ))

    print(f"\n  {label}: {sent_count} sent, {skipped_count} skipped.")
    return sent_count


def _export_call_list(dry_run: bool, sme_leads: list = None):
    """
    Export today's cold call list: 20 SME leads with phone numbers.

    Saves to data/call_list_YYYY-MM-DD.csv for manual dialing.
    Phone-first priority: leads with phone numbers ranked highest.
    """
    if sme_leads is None:
        sme_leads = sheets.get_leads("sme")

    # Filter to leads with phone numbers that haven't been called yet
    callable_leads = [
        l for l in sme_leads
        if l.phone and l.status in ("new", "contacted")
        and l.next_action not in ("done",)
    ]

    # Also include leads without phone numbers (manual lookup possible)
    no_phone_leads = [
        l for l in sme_leads
        if not l.phone and l.status == "new"
    ]

    # Phone-first, then fill remaining slots from no-phone leads
    call_list = callable_leads[:MAX_COLD_CALL_NUMBERS_PER_DAY]
    remaining_slots = MAX_COLD_CALL_NUMBERS_PER_DAY - len(call_list)
    if remaining_slots > 0:
        call_list.extend(no_phone_leads[:remaining_slots])

    if not call_list:
        print("  No SME leads available for calling. Add more leads.")
        return

    output_path = os.path.join(
        os.path.dirname(__file__), "..", "data",
        f"call_list_{date.today().isoformat()}.csv"
    )
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    print(f"  {len(call_list)} leads for cold calling today:")
    for lead in call_list:
        phone_display = lead.phone if lead.phone else "[no phone — look up manually]"
        print(f"    {lead.full_name} | {lead.company} | {phone_display}")

    if not dry_run:
        with open(output_path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["Name", "Company", "Title", "Phone", "Email", "LinkedIn", "Hook", "Status"])
            for lead in call_list:
                writer.writerow([
                    lead.full_name, lead.company, lead.title,
                    lead.phone, lead.email, lead.linkedin_url,
                    lead.personalization_hook, lead.status,
                ])
        print(f"\n  Call list saved to: {output_path}")
        print(f"  Open this CSV for your calling session today.\n")


def _check_and_update_replies(all_leads: list, dry_run: bool):
    try:
        replies = email_client.check_replies(since_days=1)
        if not replies:
            print("      No new replies.\n")
            return

        print(f"      Found {len(replies)} message(s) in inbox.\n")
        lead_by_email = {l.email.lower(): l for l in all_leads if l.email}

        for reply in replies:
            from_email = _extract_email(reply.get("from", ""))
            if from_email in lead_by_email:
                lead = lead_by_email[from_email]
                if lead.status == "contacted":
                    print(f"      [REPLY] {lead.full_name} ({lead.company}) replied — SCHEDULE A CALL!")
                    if not dry_run:
                        lead.status = "replied"
                        lead.next_action = "call"
                        sheets.update_lead(lead)
                        sheets.add_touchpoint(Touchpoint(
                            lead_id=lead.lead_id,
                            channel="email",
                            direction="inbound",
                            subject=reply.get("subject", ""),
                            body_preview=reply.get("snippet", "")[:200],
                            outcome="replied",
                        ))
    except Exception as e:
        print(f"      [WARNING] Could not check replies: {e}\n")


def _run_job_search(dry_run: bool):
    print("\n[JOB SEARCH] Scanning bank job boards...")
    try:
        from agents.job_search.scraper import scrape_all_banks
        from agents.job_search.filter import filter_relevant_jobs

        all_jobs = scrape_all_banks()
        relevant = filter_relevant_jobs(all_jobs)

        if not relevant:
            print("  No new relevant job postings found.\n")
            return

        print(f"  {len(relevant)} new posting(s):")
        for job in relevant:
            print(f"  - {job.company}: {job.title}")
            print(f"    {job.url}")

        if not dry_run:
            added = sheets.add_jobs_bulk(relevant)
            print(f"  {added} job(s) added to Jobs tab.\n")
    except Exception as e:
        print(f"  [WARNING] Job search error: {e}\n")


def _show_pipeline_status():
    sme_leads = sheets.get_leads("sme")
    bank_leads = sheets.get_leads("bank")
    for label, leads in [("SME Pipeline", sme_leads), ("Bank VP Pipeline", bank_leads)]:
        stats = scheduler.get_reply_summary(leads)
        sme_with_phone = sum(1 for l in leads if l.phone) if label == "SME Pipeline" else 0
        print(f"\n  {label}:")
        print(f"    New:             {stats['new']}")
        print(f"    Contacted:       {stats['contacted']}")
        print(f"    Replied:         {stats['replied']}  ← SCHEDULE CALLS")
        print(f"    Call Scheduled:  {stats['call_scheduled']}")
        print(f"    Closed Won:      {stats['closed_won']}")
        print(f"    Total:           {stats['total_leads']}")
        if label == "SME Pipeline":
            print(f"    With Phone:      {sme_with_phone}  (available for cold calling)")


def _print_summary(sme_leads: list, bank_leads: list):
    print("\n" + "="*60)
    print("  TODAY'S CHECKLIST")
    print("="*60)
    _show_pipeline_status()
    print("\n  To-do:")
    print(f"  [ ] Cold call today's list: data/call_list_{date.today().isoformat()}.csv")
    print(f"  [ ] Send 5-10 LinkedIn connection requests to bank VPs")
    print(f"  [ ] Reply to any Gmail replies (book calls immediately)")
    print(f"  [ ] Update CRM for any call outcomes")
    print(f"\n  Tonight: python scripts/daily_run.py --mode jobs\n")


def _prompt_send_decision(lead: Lead) -> str:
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
    print(f"\n  Current subject: {subject}")
    new_subject = input("  New subject (Enter to keep): ").strip()
    if new_subject:
        subject = new_subject
    print(f"\n  Current body:\n  {body}\n")
    print("  Paste new body (type END on its own line when done, or Enter to keep):")
    lines = []
    while True:
        line = input()
        if line == "END":
            break
        if line == "" and not lines:
            return subject, body
        lines.append(line)
    if lines:
        body = "\n".join(lines)
    return subject, body


def _extract_email(from_header: str) -> str:
    if "<" in from_header:
        return from_header.split("<")[1].rstrip(">").strip().lower()
    return from_header.strip().lower()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ZH Financial Consulting Daily Outreach Runner")
    parser.add_argument(
        "--mode",
        choices=["draft", "auto", "jobs", "leads", "calls"],
        default="draft",
        help="draft=review before send | auto=send all | jobs=job search | leads=pipeline | calls=export call list",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate and print without sending or writing to CRM",
    )
    args = parser.parse_args()
    run_daily(mode=args.mode, dry_run=args.dry_run)
