from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional
import uuid


@dataclass
class Lead:
    first_name: str
    last_name: str
    company: str
    title: str
    lead_type: str  # "sme" or "bank"

    lead_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    email: str = ""
    phone: str = ""
    linkedin_url: str = ""
    source: str = ""  # apollo / linkedin / babson / manual
    status: str = "new"  # new / contacted / replied / call_scheduled / closed_won / closed_lost
    last_contact_date: Optional[str] = None  # ISO date string
    next_action: str = "email_1"  # email_1 / follow_up_1 / follow_up_2 / call / done
    notes: str = ""
    personalization_hook: str = ""

    # Bank-specific
    bank_name: str = ""
    division: str = ""  # investment_banking / corporate_banking / etc.

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    @property
    def days_since_contact(self) -> Optional[int]:
        if not self.last_contact_date:
            return None
        last = date.fromisoformat(self.last_contact_date)
        return (date.today() - last).days

    def to_sheet_row(self) -> list:
        """Serialize to a flat list for Google Sheets."""
        return [
            self.lead_id, self.first_name, self.last_name, self.company,
            self.title, self.email, self.phone, self.linkedin_url,
            self.source, self.status, self.last_contact_date or "",
            self.next_action, self.notes, self.personalization_hook,
            self.bank_name, self.division,
        ]

    @classmethod
    def from_sheet_row(cls, row: list, lead_type: str = "sme") -> "Lead":
        """Deserialize from a Google Sheets row."""
        # Pad row to expected length
        row = row + [""] * (16 - len(row))
        return cls(
            lead_id=row[0] or str(uuid.uuid4())[:8],
            first_name=row[1],
            last_name=row[2],
            company=row[3],
            title=row[4],
            email=row[5],
            phone=row[6],
            linkedin_url=row[7],
            source=row[8],
            status=row[9] or "new",
            last_contact_date=row[10] or None,
            next_action=row[11] or "email_1",
            notes=row[12],
            personalization_hook=row[13],
            bank_name=row[14],
            division=row[15],
            lead_type=lead_type,
        )


@dataclass
class Touchpoint:
    lead_id: str
    channel: str        # email / linkedin / phone
    direction: str      # outbound / inbound
    subject: str = ""
    body_preview: str = ""  # First 200 chars
    outcome: str = "sent"   # sent / opened / replied / bounced / scheduled

    touchpoint_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_sheet_row(self) -> list:
        return [
            self.touchpoint_id, self.lead_id, self.channel, self.direction,
            self.timestamp, self.subject, self.body_preview[:200], self.outcome,
        ]


@dataclass
class JobPosting:
    company: str
    title: str
    url: str

    job_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    posted_date: str = ""
    deadline: str = ""
    status: str = "found"   # found / applied / interviewing / rejected / offer
    referral_contact: str = ""  # lead_id if applicable
    notes: str = ""

    def to_sheet_row(self) -> list:
        return [
            self.job_id, self.company, self.title, self.url,
            self.posted_date, self.deadline, self.status,
            self.referral_contact, self.notes,
        ]
