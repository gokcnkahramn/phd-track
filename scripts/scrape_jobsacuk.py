"""Daily scan of jobs.ac.uk (UK academic jobs portal) for sports-analytics PhD listings.

jobs.ac.uk returns full server-rendered HTML for a keyword search, no token/session
needed, and the result count for a narrow query is small enough that pagination
usually isn't required — but we page anyway in case a query gets more hits.
"""
import re
import sys
import time
import urllib.parse
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from common import (
    PHD_TERMS,
    SPORT_TERMS,
    contains_any_term,
    load_seen,
    save_seen,
    append_results,
    record_organisation,
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/123.0 Safari/537.36"
    )
}

SEARCH_URL = "https://www.jobs.ac.uk/search/"
SOURCE_NAME = "jobs.ac.uk"

KEYWORDS = [
    "sports analytics",
    "football analytics",
    "sports data science",
    "sports performance analysis",
]

REQUEST_DELAY_SECONDS = 2.0
MAX_PAGES_PER_KEYWORD = 3


def fetch_page(keyword: str, page: int, retries: int = 3) -> str:
    params = {"keywords": keyword}
    if page:
        params["pagesize"] = 10
        params["pagenumber"] = page + 1
    url = f"{SEARCH_URL}?{urllib.parse.urlencode(params)}"
    last_exc = None
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=30)
            resp.raise_for_status()
            return resp.text
        except requests.RequestException as exc:
            last_exc = exc
            time.sleep(REQUEST_DELAY_SECONDS * (attempt + 2))
    raise last_exc


def parse_listings(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    listings = []
    for block in soup.select("div.j-search-result__result"):
        advert_id = block.get("data-advert-id", "")
        link_el = block.select_one("div.j-search-result__text a")
        if not link_el or not advert_id:
            continue
        title = link_el.get_text(strip=True)
        href = link_el.get("href", "")
        link = urllib.parse.urljoin("https://www.jobs.ac.uk", href)

        employer_el = block.select_one("div.j-search-result__employer")
        employer = employer_el.get_text(strip=True) if employer_el else ""

        department_el = block.select_one("div.j-search-result__department")
        department = department_el.get_text(strip=True) if department_el else ""

        text = block.get_text(" ", strip=True)
        location_match = re.search(r"Location:\s*([^:]+?)(?:Salary:|Date Placed:|$)", text)
        location = location_match.group(1).strip() if location_match else ""

        salary_match = re.search(r"Salary:\s*(.+?)(?:Date Placed:|$)", text)
        salary = salary_match.group(1).strip() if salary_match else ""

        closes_el = block.select_one("span.j-search-result__date--blue")
        closes = closes_el.get_text(strip=True) if closes_el else ""

        listings.append(
            {
                "id": f"jobsacuk-{advert_id}",
                "title": title,
                "link": link,
                "organisation": employer,
                "department": department,
                "location": location,
                "salary": salary,
                "closes": closes,
            }
        )
    return listings


def fetch_results(keyword: str) -> list[dict]:
    all_listings: list[dict] = []
    seen_ids_this_query = set()
    for page in range(MAX_PAGES_PER_KEYWORD):
        html = fetch_page(keyword, page)
        listings = parse_listings(html)
        new = [item for item in listings if item["id"] not in seen_ids_this_query]
        if not new:
            break
        for item in new:
            seen_ids_this_query.add(item["id"])
        all_listings.extend(new)
        time.sleep(REQUEST_DELAY_SECONDS)
    return all_listings


def is_relevant(listing: dict) -> bool:
    haystack = f" {listing['title']} {listing['department']} ".lower()
    has_sport = contains_any_term(haystack, SPORT_TERMS)
    is_phd = contains_any_term(haystack, PHD_TERMS)
    # jobs.ac.uk titles are short — require sport+PhD only (not also "analytics"),
    # since a PhD studentship explicitly about football/sport is worth surfacing
    # even without the word "analytics" (e.g. "women's football stadiums").
    return is_phd and has_sport


def guess_country(location: str) -> str:
    return "Ireland" if "ireland" in location.lower() else "United Kingdom"


def main() -> None:
    seen = load_seen(SOURCE_NAME)
    new_listings = []

    for keyword in KEYWORDS:
        try:
            results = fetch_results(keyword)
        except requests.RequestException as exc:
            print(f"WARN: fetch failed for '{keyword}': {exc}", file=sys.stderr)
            continue

        for listing in results:
            if not is_relevant(listing):
                continue
            record_organisation(
                listing["organisation"], guess_country(listing["location"]), SOURCE_NAME, listing["title"]
            )
            if listing["id"] in seen:
                continue
            seen[listing["id"]] = {"title": listing["title"]}
            new_listings.append(listing)

    unique = {item["id"]: item for item in new_listings}
    new_listings = list(unique.values())

    if new_listings:
        lines = []
        for item in sorted(new_listings, key=lambda x: x["title"]):
            lines.append(f"## [{item['title']}]({item['link']})")
            lines.append(f"- Kaynak: {SOURCE_NAME}")
            lines.append(f"- Kurum: {item['organisation'] or '—'}")
            lines.append(f"- Bölüm: {item['department'] or '—'}")
            lines.append(f"- Konum: {item['location'] or '—'}")
            lines.append(f"- Maaş: {item['salary'] or '—'}")
            lines.append(f"- Son başvuru: {item['closes'] or '—'}")
            lines.append("")
        append_results(lines)
        print(f"{len(new_listings)} yeni ilan bulundu ({SOURCE_NAME})")
    else:
        print(f"Yeni ilan bulunamadı ({SOURCE_NAME}).")

    save_seen(SOURCE_NAME, seen)


if __name__ == "__main__":
    main()
