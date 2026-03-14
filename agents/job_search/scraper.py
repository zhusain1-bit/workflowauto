"""
Bank job board scraper for internship/analyst positions.

Targets: Goldman Sachs, JPMorgan, Morgan Stanley, Wells Fargo, LinkedIn Jobs.
Gracefully handles failures — if one board is down, others still run.
"""

import re
import time
import requests
from bs4 import BeautifulSoup
from datetime import date

from crm.models import JobPosting

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}
REQUEST_TIMEOUT = 15
BETWEEN_REQUESTS_DELAY = 1.5  # Seconds between requests — be polite

INTERNSHIP_KEYWORDS = [
    "summer analyst", "summer associate", "intern", "internship",
    "investment banking", "corporate banking", "finance intern",
    "analyst program", "associate program",
]


# ---------------------------------------------------------------------------
# Individual scrapers
# ---------------------------------------------------------------------------

def scrape_linkedin_jobs(keywords: str = "summer analyst intern banking", location: str = "United States") -> list[JobPosting]:
    """
    Scrape LinkedIn public job search (no auth required for search results).
    Returns up to 25 postings per search.
    """
    url = "https://www.linkedin.com/jobs/search/"
    params = {
        "keywords": keywords,
        "location": location,
        "f_TPR": "r604800",  # Past week
        "f_E": "1",          # Internship experience level
    }

    try:
        resp = requests.get(url, params=params, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        jobs = []
        cards = soup.find_all("div", class_=re.compile(r"job-search-card"))

        for card in cards[:25]:
            title_tag = card.find("h3", class_=re.compile(r"base-search-card__title"))
            company_tag = card.find("h4", class_=re.compile(r"base-search-card__subtitle"))
            link_tag = card.find("a", class_=re.compile(r"base-card__full-link"))
            date_tag = card.find("time")

            if not (title_tag and company_tag and link_tag):
                continue

            jobs.append(JobPosting(
                company=company_tag.get_text(strip=True),
                title=title_tag.get_text(strip=True),
                url=link_tag.get("href", "").split("?")[0],
                posted_date=date_tag.get("datetime", "") if date_tag else "",
            ))

        return jobs
    except Exception as e:
        print(f"  [LinkedIn Jobs] Error: {e}")
        return []


def scrape_goldman_sachs_jobs() -> list[JobPosting]:
    """Scrape Goldman Sachs careers page for summer analyst / intern roles."""
    url = "https://higher.gs.com/roles"
    params = {"query": "summer analyst intern 2026"}

    try:
        resp = requests.get(url, params=params, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        jobs = []
        # GS uses React — try to find job data in script tags
        scripts = soup.find_all("script", type="application/ld+json")
        for script in scripts:
            try:
                import json
                data = json.loads(script.string or "")
                if isinstance(data, list):
                    for item in data:
                        if item.get("@type") == "JobPosting":
                            jobs.append(JobPosting(
                                company="Goldman Sachs",
                                title=item.get("title", ""),
                                url=item.get("url", url),
                                posted_date=item.get("datePosted", ""),
                                deadline=item.get("validThrough", ""),
                            ))
            except Exception:
                continue

        # Fallback: parse visible job cards
        if not jobs:
            for card in soup.find_all("div", class_=re.compile(r"job|role|position", re.I))[:20]:
                title_tag = card.find(["h2", "h3", "h4"])
                link_tag = card.find("a")
                if title_tag and link_tag:
                    href = link_tag.get("href", "")
                    if href and not href.startswith("http"):
                        href = f"https://higher.gs.com{href}"
                    jobs.append(JobPosting(
                        company="Goldman Sachs",
                        title=title_tag.get_text(strip=True),
                        url=href or url,
                    ))

        return jobs
    except Exception as e:
        print(f"  [Goldman Sachs] Error: {e}")
        return []


def scrape_jpmorgan_jobs() -> list[JobPosting]:
    """Scrape JPMorgan Chase careers for internship positions."""
    url = "https://careers.jpmorgan.com/us/en/jobs/search"
    params = {"keyword": "summer analyst intern 2026", "location": "United States"}

    try:
        resp = requests.get(url, params=params, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        jobs = []
        for card in soup.find_all(["li", "div"], class_=re.compile(r"job|position|result", re.I))[:20]:
            title_tag = card.find(["h2", "h3", "h4", "span"], class_=re.compile(r"title|name", re.I))
            link_tag = card.find("a")
            if title_tag and link_tag:
                href = link_tag.get("href", "")
                if href and not href.startswith("http"):
                    href = f"https://careers.jpmorgan.com{href}"
                jobs.append(JobPosting(
                    company="JPMorgan Chase",
                    title=title_tag.get_text(strip=True),
                    url=href or url,
                ))

        return jobs
    except Exception as e:
        print(f"  [JPMorgan] Error: {e}")
        return []


def scrape_morgan_stanley_jobs() -> list[JobPosting]:
    """Scrape Morgan Stanley careers for analyst/intern positions."""
    url = "https://www.morganstanley.com/people-opportunities/students-graduates/programs"

    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        jobs = []
        for card in soup.find_all(["div", "article"], class_=re.compile(r"program|job|card", re.I))[:20]:
            title_tag = card.find(["h2", "h3", "h4"])
            link_tag = card.find("a")
            if title_tag:
                href = (link_tag.get("href", "") if link_tag else "") or url
                if href and not href.startswith("http"):
                    href = f"https://www.morganstanley.com{href}"
                jobs.append(JobPosting(
                    company="Morgan Stanley",
                    title=title_tag.get_text(strip=True),
                    url=href,
                ))

        return jobs
    except Exception as e:
        print(f"  [Morgan Stanley] Error: {e}")
        return []


def scrape_wells_fargo_jobs() -> list[JobPosting]:
    """Scrape Wells Fargo jobs for internship positions."""
    url = "https://jobs.wellsfargo.com/search-jobs/intern"

    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        jobs = []
        for item in soup.find_all("li", class_=re.compile(r"job|position", re.I))[:20]:
            title_tag = item.find(["h2", "h3", "a"])
            link_tag = item.find("a")
            if title_tag:
                href = (link_tag.get("href", "") if link_tag else "") or url
                if href and not href.startswith("http"):
                    href = f"https://jobs.wellsfargo.com{href}"
                jobs.append(JobPosting(
                    company="Wells Fargo",
                    title=title_tag.get_text(strip=True),
                    url=href,
                ))

        return jobs
    except Exception as e:
        print(f"  [Wells Fargo] Error: {e}")
        return []


# ---------------------------------------------------------------------------
# Main aggregator
# ---------------------------------------------------------------------------

SCRAPERS = [
    ("LinkedIn Jobs", scrape_linkedin_jobs),
    ("Goldman Sachs", scrape_goldman_sachs_jobs),
    ("JPMorgan", scrape_jpmorgan_jobs),
    ("Morgan Stanley", scrape_morgan_stanley_jobs),
    ("Wells Fargo", scrape_wells_fargo_jobs),
]


def scrape_all_banks() -> list[JobPosting]:
    """
    Run all scrapers, aggregate results.
    Failed scrapers are skipped gracefully.
    """
    all_jobs = []

    for name, scraper_fn in SCRAPERS:
        print(f"  Scraping {name}...")
        try:
            jobs = scraper_fn()
            print(f"    Found {len(jobs)} postings")
            all_jobs.extend(jobs)
        except Exception as e:
            print(f"    Error: {e}")
        time.sleep(BETWEEN_REQUESTS_DELAY)

    return all_jobs
