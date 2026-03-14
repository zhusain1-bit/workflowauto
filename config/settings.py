import os
from dotenv import load_dotenv

load_dotenv()

# Anthropic
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# Google
SPREADSHEET_ID = os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID", "")
GMAIL_SENDER = os.getenv("GMAIL_SENDER_ADDRESS", "")

# Lead data
APOLLO_API_KEY = os.getenv("APOLLO_API_KEY", "")
HUNTER_API_KEY = os.getenv("HUNTER_API_KEY", "")

# Your info
YOUR_NAME = os.getenv("YOUR_NAME", "")
YOUR_SCHOOL = os.getenv("YOUR_SCHOOL", "Babson College")
YOUR_COMPANY = os.getenv("YOUR_COMPANY", "ZH Financial Consulting")
CALENDLY_LINK = os.getenv("CALENDLY_LINK", "")

# Google OAuth scopes
GOOGLE_SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/spreadsheets",
]

# Google credentials paths
CREDENTIALS_PATH = os.path.join(os.path.dirname(__file__), "credentials.json")
TOKEN_PATH = os.path.join(os.path.dirname(__file__), "token.json")

# Sheet tab names
SHEET_SME = "SME_Leads"
SHEET_BANK = "Bank_Leads"
SHEET_TOUCHPOINTS = "Touchpoints"
SHEET_JOBS = "Jobs"

# Outreach limits (deliverability warmup)
MAX_EMAILS_PER_DAY = 10       # Increase to 20 in week 2, 40 in week 3+
MAX_LINKEDIN_PER_DAY = 20     # Connection requests

# Follow-up timing (days)
FOLLOWUP_1_DELAY = 3
FOLLOWUP_2_DELAY = 5


def validate_config():
    missing = []
    required = {
        "ANTHROPIC_API_KEY": ANTHROPIC_API_KEY,
        "GOOGLE_SHEETS_SPREADSHEET_ID": SPREADSHEET_ID,
        "GMAIL_SENDER_ADDRESS": GMAIL_SENDER,
    }
    for name, val in required.items():
        if not val:
            missing.append(name)
    if missing:
        print(f"[WARNING] Missing environment variables: {', '.join(missing)}")
        print("Copy .env.example to .env and fill in your keys.")
    return len(missing) == 0
