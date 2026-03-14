"""
Job posting relevance scoring and deduplication.

Scores postings based on title match, division relevance, and recency.
Caches seen job URLs in SQLite to avoid re-alerting on the same postings.
"""

import sqlite3
import os
from crm.models import JobPosting

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "cache.db")

RELEVANT_TITLES = [
    "summer analyst", "summer associate", "intern", "internship",
    "investment banking", "corporate banking", "finance intern",
    "analyst program", "associate program", "rotational",
    "full-time analyst", "junior analyst",
]

RELEVANT_DIVISIONS = [
    "investment banking", "ibd", "corporate finance", "financial advisory",
    "m&a", "capital markets", "equity", "fixed income", "structured finance",
    "corporate banking", "commercial banking",
]

EXCLUDE_TITLES = [
    "software engineer", "data engineer", "developer", "devops",
    "marketing", "hr", "human resources", "operations", "legal",
    "compliance officer",  # Some compliance roles are fine but filter these
]


def score_job_relevance(job: JobPosting) -> int:
    """
    Score a job posting 0-100.
    Returns 0 if irrelevant (should be filtered out).
    """
    title_lower = job.title.lower()
    score = 0

    # Hard exclude non-finance roles
    if any(w in title_lower for w in EXCLUDE_TITLES):
        return 0

    # Must have at least one relevant title keyword
    title_match = any(kw in title_lower for kw in RELEVANT_TITLES)
    division_match = any(kw in title_lower for kw in RELEVANT_DIVISIONS)

    if not (title_match or division_match):
        return 0

    score += 40 if title_match else 20
    score += 30 if division_match else 0

    # Bonus for summer/intern timing
    if "summer" in title_lower or "2026" in job.title:
        score += 20

    # Bonus for target banks
    company_lower = job.company.lower()
    top_banks = ["goldman", "jp morgan", "jpmorgan", "morgan stanley", "wells fargo",
                 "bank of america", "citibank", "citi", "barclays", "ubs", "credit suisse",
                 "deutsche bank", "lazard", "evercore", "moelis", "piper sandler"]
    if any(b in company_lower for b in top_banks):
        score += 10

    return min(100, score)


def filter_relevant_jobs(jobs: list[JobPosting], min_score: int = 40) -> list[JobPosting]:
    """
    Filter and sort jobs by relevance score.
    Removes jobs already seen in cache.
    """
    # Score all
    scored = [(job, score_job_relevance(job)) for job in jobs]

    # Filter below threshold
    scored = [(job, score) for job, score in scored if score >= min_score]

    # Remove already-seen jobs
    seen_urls = _get_seen_urls()
    scored = [(job, score) for job, score in scored if job.url not in seen_urls]

    # Sort by score descending
    scored.sort(key=lambda x: x[1], reverse=True)

    result = [job for job, _ in scored]

    # Mark as seen
    if result:
        _mark_seen([job.url for job in result])

    return result


# ---------------------------------------------------------------------------
# SQLite cache for seen job URLs
# ---------------------------------------------------------------------------

def _ensure_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS seen_jobs (
            url TEXT PRIMARY KEY,
            seen_at TEXT DEFAULT (datetime('now'))
        )
    """)
    conn.commit()
    conn.close()


def _get_seen_urls() -> set:
    _ensure_db()
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT url FROM seen_jobs").fetchall()
    conn.close()
    return {row[0] for row in rows}


def _mark_seen(urls: list[str]):
    _ensure_db()
    conn = sqlite3.connect(DB_PATH)
    conn.executemany(
        "INSERT OR IGNORE INTO seen_jobs (url) VALUES (?)",
        [(url,) for url in urls],
    )
    conn.commit()
    conn.close()


def clear_job_cache():
    """Reset seen jobs cache — use this if you want to re-see all jobs."""
    _ensure_db()
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM seen_jobs")
    conn.commit()
    conn.close()
    print("Job cache cleared.")
