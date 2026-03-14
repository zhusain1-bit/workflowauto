"""
Google Sheets CRM interface.

All agents read and write through this module.
Correctness here prevents duplicate sends and status drift.
"""

import os
from typing import Optional
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from config.settings import (
    SPREADSHEET_ID, CREDENTIALS_PATH, TOKEN_PATH, GOOGLE_SCOPES,
    SHEET_SME, SHEET_BANK, SHEET_TOUCHPOINTS, SHEET_JOBS,
)
from crm.models import Lead, Touchpoint, JobPosting


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def get_sheets_service():
    creds = _get_credentials()
    return build("sheets", "v4", credentials=creds).spreadsheets()


def _get_credentials():
    creds = None
    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, GOOGLE_SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, GOOGLE_SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_PATH, "w") as f:
            f.write(creds.to_json())
    return creds


# ---------------------------------------------------------------------------
# Lead operations
# ---------------------------------------------------------------------------

def get_leads(lead_type: str = "sme") -> list[Lead]:
    """Read all leads from the appropriate sheet tab."""
    tab = SHEET_SME if lead_type == "sme" else SHEET_BANK
    service = get_sheets_service()
    result = service.values().get(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{tab}!A2:P",
    ).execute()
    rows = result.get("values", [])
    return [Lead.from_sheet_row(row, lead_type=lead_type) for row in rows if row and row[0]]


def get_lead_by_id(lead_id: str, lead_type: str = "sme") -> Optional[Lead]:
    leads = get_leads(lead_type)
    for lead in leads:
        if lead.lead_id == lead_id:
            return lead
    return None


def add_lead(lead: Lead) -> None:
    """Append a new lead row to the appropriate tab."""
    tab = SHEET_SME if lead.lead_type == "sme" else SHEET_BANK
    service = get_sheets_service()
    service.values().append(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{tab}!A:P",
        valueInputOption="RAW",
        insertDataOption="INSERT_ROWS",
        body={"values": [lead.to_sheet_row()]},
    ).execute()


def update_lead(lead: Lead) -> None:
    """Find and update an existing lead row by lead_id."""
    tab = SHEET_SME if lead.lead_type == "sme" else SHEET_BANK
    service = get_sheets_service()

    result = service.values().get(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{tab}!A:A",
    ).execute()
    id_column = result.get("values", [])

    for i, row in enumerate(id_column):
        if row and row[0] == lead.lead_id:
            row_number = i + 1  # Sheets is 1-indexed, row 1 is header
            service.values().update(
                spreadsheetId=SPREADSHEET_ID,
                range=f"{tab}!A{row_number}:P{row_number}",
                valueInputOption="RAW",
                body={"values": [lead.to_sheet_row()]},
            ).execute()
            return
    # If not found, append as new row
    add_lead(lead)


def add_leads_bulk(leads: list[Lead]) -> int:
    """Append multiple leads at once. Returns count added."""
    if not leads:
        return 0
    tab = SHEET_SME if leads[0].lead_type == "sme" else SHEET_BANK
    service = get_sheets_service()

    # Get existing lead_ids to deduplicate
    existing = {lead.lead_id for lead in get_leads(leads[0].lead_type)}
    new_leads = [l for l in leads if l.lead_id not in existing]

    if not new_leads:
        return 0

    service.values().append(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{tab}!A:P",
        valueInputOption="RAW",
        insertDataOption="INSERT_ROWS",
        body={"values": [l.to_sheet_row() for l in new_leads]},
    ).execute()
    return len(new_leads)


# ---------------------------------------------------------------------------
# Touchpoint operations
# ---------------------------------------------------------------------------

def add_touchpoint(touchpoint: Touchpoint) -> None:
    service = get_sheets_service()
    service.values().append(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{SHEET_TOUCHPOINTS}!A:H",
        valueInputOption="RAW",
        insertDataOption="INSERT_ROWS",
        body={"values": [touchpoint.to_sheet_row()]},
    ).execute()


def get_touchpoints_for_lead(lead_id: str) -> list[Touchpoint]:
    service = get_sheets_service()
    result = service.values().get(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{SHEET_TOUCHPOINTS}!A2:H",
    ).execute()
    rows = result.get("values", [])
    touchpoints = []
    for row in rows:
        if len(row) >= 2 and row[1] == lead_id:
            row = row + [""] * (8 - len(row))
            touchpoints.append(Touchpoint(
                touchpoint_id=row[0],
                lead_id=row[1],
                channel=row[2],
                direction=row[3],
                timestamp=row[4],
                subject=row[5],
                body_preview=row[6],
                outcome=row[7],
            ))
    return touchpoints


# ---------------------------------------------------------------------------
# Job operations
# ---------------------------------------------------------------------------

def add_job(job: JobPosting) -> None:
    service = get_sheets_service()
    service.values().append(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{SHEET_JOBS}!A:I",
        valueInputOption="RAW",
        insertDataOption="INSERT_ROWS",
        body={"values": [job.to_sheet_row()]},
    ).execute()


def get_jobs() -> list[JobPosting]:
    service = get_sheets_service()
    result = service.values().get(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{SHEET_JOBS}!A2:I",
    ).execute()
    rows = result.get("values", [])
    jobs = []
    for row in rows:
        row = row + [""] * (9 - len(row))
        jobs.append(JobPosting(
            job_id=row[0],
            company=row[1],
            title=row[2],
            url=row[3],
            posted_date=row[4],
            deadline=row[5],
            status=row[6],
            referral_contact=row[7],
            notes=row[8],
        ))
    return jobs


def add_jobs_bulk(jobs: list[JobPosting]) -> int:
    if not jobs:
        return 0
    existing_urls = {job.url for job in get_jobs()}
    new_jobs = [j for j in jobs if j.url not in existing_urls]
    if not new_jobs:
        return 0
    service = get_sheets_service()
    service.values().append(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{SHEET_JOBS}!A:I",
        valueInputOption="RAW",
        insertDataOption="INSERT_ROWS",
        body={"values": [j.to_sheet_row() for j in new_jobs]},
    ).execute()
    return len(new_jobs)


# ---------------------------------------------------------------------------
# Sheet setup (run once)
# ---------------------------------------------------------------------------

def setup_sheet_headers() -> None:
    """Create tabs and write headers. Run once when setting up the spreadsheet."""
    service = get_sheets_service()

    # First, create any missing tabs
    tab_names = [SHEET_SME, SHEET_BANK, SHEET_TOUCHPOINTS, SHEET_JOBS]
    spreadsheet = service.get(spreadsheetId=SPREADSHEET_ID).execute()
    existing_tabs = {s["properties"]["title"] for s in spreadsheet.get("sheets", [])}

    requests_body = []
    for tab in tab_names:
        if tab not in existing_tabs:
            requests_body.append({
                "addSheet": {"properties": {"title": tab}}
            })

    if requests_body:
        service.batchUpdate(
            spreadsheetId=SPREADSHEET_ID,
            body={"requests": requests_body},
        ).execute()
        print(f"  Created {len(requests_body)} new tab(s).")

    headers = {
        SHEET_SME: [[
            "lead_id", "first_name", "last_name", "company", "title",
            "email", "phone", "linkedin_url", "source", "status",
            "last_contact_date", "next_action", "notes", "personalization_hook",
            "bank_name", "division",
        ]],
        SHEET_BANK: [[
            "lead_id", "first_name", "last_name", "company", "title",
            "email", "phone", "linkedin_url", "source", "status",
            "last_contact_date", "next_action", "notes", "personalization_hook",
            "bank_name", "division",
        ]],
        SHEET_TOUCHPOINTS: [[
            "touchpoint_id", "lead_id", "channel", "direction",
            "timestamp", "subject", "body_preview", "outcome",
        ]],
        SHEET_JOBS: [[
            "job_id", "company", "title", "url", "posted_date",
            "deadline", "status", "referral_contact", "notes",
        ]],
    }

    for tab, header in headers.items():
        service.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{tab}!A1",
            valueInputOption="RAW",
            body={"values": header},
        ).execute()
        print(f"  Headers set for tab: {tab}")
