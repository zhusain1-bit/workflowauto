import os
from dotenv import load_dotenv

load_dotenv()

# Anthropic
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# Google (Sheets only — Gmail replaced by Power Automate)
SPREADSHEET_ID = os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID", "")

# Power Automate (Babson Outlook email sending)
POWER_AUTOMATE_SEND_URL = os.getenv("POWER_AUTOMATE_SEND_URL", "")
BABSON_EMAIL = os.getenv("BABSON_EMAIL", "")

# Lead data
APOLLO_API_KEY = os.getenv("APOLLO_API_KEY", "")
HUNTER_API_KEY = os.getenv("HUNTER_API_KEY", "")

# Your info
YOUR_NAME = os.getenv("YOUR_NAME", "")
YOUR_SCHOOL = os.getenv("YOUR_SCHOOL", "Babson College")
YOUR_COMPANY = os.getenv("YOUR_COMPANY", "ZH Financial Consulting")
CALENDLY_LINK = os.getenv("CALENDLY_LINK", "")

# Google OAuth scopes (Sheets only)
GOOGLE_SCOPES = [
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

# Daily outreach targets
MAX_SME_EMAILS_PER_DAY = 20         # 20 personalized SME emails/day
MAX_BANK_EMAILS_PER_DAY = 20        # 20 personalized bank VP emails/day
MAX_EMAILS_PER_DAY = 40             # Total cap (SME + bank combined)
MAX_COLD_CALL_NUMBERS_PER_DAY = 20  # Phone numbers exported for manual calling
MAX_LINKEDIN_PER_DAY = 20           # LinkedIn connection requests

# Deliverability warmup schedule
# Week 1: 10/day | Week 2: 20/day | Week 3+: 40/day
# Override in .env as DAILY_EMAIL_LIMIT=20
DAILY_EMAIL_LIMIT = int(os.getenv("DAILY_EMAIL_LIMIT", str(MAX_EMAILS_PER_DAY)))

# Follow-up timing (days)
FOLLOWUP_1_DELAY = 3
FOLLOWUP_2_DELAY = 5


def validate_config():
    missing = []
    required = {
        "ANTHROPIC_API_KEY": ANTHROPIC_API_KEY,
        "GOOGLE_SHEETS_SPREADSHEET_ID": SPREADSHEET_ID,
        "POWER_AUTOMATE_SEND_URL": POWER_AUTOMATE_SEND_URL,
        "BABSON_EMAIL": BABSON_EMAIL,
    }
    for name, val in required.items():
        if not val:
            missing.append(name)
    if missing:
        print(f"[WARNING] Missing environment variables: {', '.join(missing)}")
        print("Copy .env.example to .env and fill in your keys.")
    return len(missing) == 0
