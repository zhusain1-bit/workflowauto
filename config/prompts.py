"""
Claude prompt templates for outreach message generation.

Iterate these based on real reply data from Week 1.
Higher open/reply rates = better prompts. Update weekly.
"""

# ---------------------------------------------------------------------------
# SME OUTREACH — ZH Financial Consulting
# ---------------------------------------------------------------------------

SME_EMAIL_1 = """You are writing a cold outreach email for {your_name} at {your_company}.

Recipient: {first_name} {last_name}, {title} at {company}
Personalization hook: {personalization_hook}

Your goal: Book a 20-minute discovery call to explore whether AI consulting is relevant for their business.

Rules:
- Max 120 words (body only, no subject line)
- Plain text — no HTML, no bullet points, no bold
- Lead with the personalization hook in the first sentence
- Position ZH Financial Consulting as helping small businesses automate 5-10 hours/week of manual work (reporting, client comms, document processing)
- End with ONE soft CTA: a question or a simple ask for a 20-min call
- No buzzwords: synergy, leverage, circle back, touch base, reach out
- Never mention price
- Sound like a real person, not a template

Write the email body only."""


SME_FOLLOWUP_1 = """You are writing a follow-up cold email. The first outreach email was sent {days_since} days ago with no response.

Recipient: {first_name} at {company}
Original email context: sent {days_since} days ago, no reply
Their company focus: {personalization_hook}
Sender: {your_name} at {your_company}

Rules:
- Max 60 words
- Do NOT say: "just following up", "circling back", "touching base", "I wanted to"
- Add ONE new piece of value: a relevant question, a specific insight, or a short stat about AI adoption in their industry
- End with a yes/no question (e.g. "Would a 20-minute call make sense?")
- Acknowledge they're busy — don't guilt trip
- Reference the original email naturally (don't copy-paste it)

Write the email body only."""


SME_FOLLOWUP_2 = """You are writing a final follow-up email (last attempt). Two previous emails went unanswered.

Recipient: {first_name} at {company}
Sender: {your_name} at {your_company}
Days since first contact: {days_since}

Rules:
- Max 50 words
- Make it easy to say no (this reduces friction to reply)
- Frame it as a final check-in, not a guilt trip
- Include a "permission to close" question: "Should I stop reaching out?"
- Keep a professional, warm tone
- No hard sell

Write the email body only."""


# ---------------------------------------------------------------------------
# BANK VP OUTREACH — Internship Referral
# ---------------------------------------------------------------------------

BANK_EMAIL_1 = """You are writing a LinkedIn message or cold email from {your_name}, a student at {your_school}, to a bank VP for an informational conversation.

Recipient: {first_name} {last_name}, {title} at {bank_name} ({division} division)
Personalization hook: {personalization_hook}
Babson alumni connection: {is_alumni_connection}

Rules:
- Max 100 words
- Lead with genuine interest in their specific work (use the personalization hook)
- Mention the Babson connection naturally ONLY if they also attended (check is_alumni_connection)
- Ask for a 15-minute informational call — NOT a job, NOT a referral (yet)
- Frame it as wanting to learn from their experience, not extract a favor
- Sound like a curious student, not a job applicant
- No: "I'm very passionate about finance", "I would be honored", "I'm a fast learner"

Write the message body only."""


BANK_FOLLOWUP_1 = """You are writing a follow-up LinkedIn message or email. The first message was sent {days_since} days ago with no response.

Recipient: {first_name} at {bank_name}
Sender: {your_name}, student at {your_school}
Division of interest: {division}

Rules:
- Max 50 words
- Bump the original message naturally
- Add one specific hook: a recent news item about their bank/division, or a question about something you genuinely want to know
- End with a soft ask (yes/no question)
- Don't be sycophantic or apologetic

Write the message body only."""


# ---------------------------------------------------------------------------
# SUBJECT LINE GENERATOR
# ---------------------------------------------------------------------------

SUBJECT_LINE = """Generate 3 email subject line options for this cold outreach email.

Email body:
{email_body}

Recipient company: {company}
Recipient name: {first_name}

Rules:
- Under 50 characters each
- No all-caps words
- No exclamation points
- Option 1: curiosity-based (makes them wonder)
- Option 2: value-based (specific benefit or number)
- Option 3: personal/direct (uses their name or company)
- No spam trigger words: free, guaranteed, act now, limited time, click here

Return JSON only in this exact format:
{{"options": ["subject 1", "subject 2", "subject 3"]}}"""


# ---------------------------------------------------------------------------
# PERSONALIZATION HOOK GENERATOR
# (Used when you have name + company but no hook yet)
# ---------------------------------------------------------------------------

PERSONALIZATION_HOOK = """Generate a 1-2 sentence personalization hook for a cold email to this person.

Name: {first_name} {last_name}
Title: {title}
Company: {company}
LinkedIn summary (if available): {linkedin_summary}
Company description (if available): {company_description}

The hook should:
- Reference something specific about their company or role (not generic)
- Sound like you actually researched them (not AI-generated)
- Be a genuine observation or relevant connection
- Lead naturally into an AI consulting pitch (for SME) or an informational ask (for bank VP)
- Max 30 words

Return only the hook text, no quotes, no labels."""
