"""Daily scan of the University of Jyväskylä's open-positions listing for
sports-analytics-adjacent PhD/doctoral researcher positions.

jyu.fi's listing is a server-rendered Drupal view (unlike most other university
career pages tried, which turned out to be JS SPAs backed by a hidden API).
It has no keyword search, so we fetch all open positions and apply our own
sport+analytics+PhD filter.
"""
import sys
import time
import urllib.parse

import requests
from bs4 import BeautifulSoup

from common import (
    PHD_TERMS,
    SPORT_TERMS,
    contains_any_term,
    load_seen,
    save_seen,
    append_results,
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/123.0 Safari/537.36"
    )
}

LIST_URL = "https://www.jyu.fi/en/about-us/work-with-us/current-vacancies-at-the-university-of-jyvaskyla"
SOURCE_NAME = "jyu.fi"

REQUEST_DELAY_SECONDS = 2.0
MAX_PAGES = 5


def fetch_page(page: int, retries: int = 3) -> str:
    url = LIST_URL
    if page:
        url += f"?page={page}"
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
    for article in soup.select("article.listing-result--openposition"):
        link_el = article.select_one("a.heading__link")
        if not link_el:
            continue
        title = link_el.get_text(strip=True)
        link = urllib.parse.urljoin("https://www.jyu.fi", link_el.get("href", ""))

        dept_el = article.select_one(".field-position-author")
        department = dept_el.get_text(strip=True) if dept_el else ""

        posted_el = article.select_one(".field-start-date time")
        posted = posted_el.get_text(strip=True) if posted_el else ""

        deadline_el = article.select_one(".field-deadline time")
        deadline = deadline_el.get_text(strip=True) if deadline_el else ""

        listings.append(
            {
                "id": f"jyu-{link}",
                "title": title,
                "link": link,
                "organisation": "University of Jyväskylä",
                "department": department,
                "posted": posted,
                "deadline": deadline,
            }
        )
    return listings


def fetch_all_listings() -> list[dict]:
    all_listings: list[dict] = []
    for page in range(MAX_PAGES):
        html = fetch_page(page)
        listings = parse_listings(html)
        if not listings:
            break
        all_listings.extend(listings)
        time.sleep(REQUEST_DELAY_SECONDS)
    return all_listings


def is_relevant(listing: dict) -> bool:
    haystack = f" {listing['title']} {listing['department']} ".lower()
    has_sport = contains_any_term(haystack, SPORT_TERMS)
    is_phd = contains_any_term(haystack, PHD_TERMS) or "doctoral researcher" in haystack
    # jyu.fi lists every open position university-wide (no keyword search), so
    # require sport+PhD only — "analytics" is too narrow given short titles here.
    return is_phd and has_sport


def main() -> None:
    seen = load_seen(SOURCE_NAME)
    new_listings = []

    try:
        results = fetch_all_listings()
    except requests.RequestException as exc:
        print(f"WARN: fetch failed: {exc}", file=sys.stderr)
        results = []

    for listing in results:
        if not is_relevant(listing):
            continue
        if listing["id"] in seen:
            continue
        seen[listing["id"]] = {"title": listing["title"]}
        new_listings.append(listing)

    if new_listings:
        lines = []
        for item in sorted(new_listings, key=lambda x: x["title"]):
            lines.append(f"## [{item['title']}]({item['link']})")
            lines.append(f"- Kaynak: {SOURCE_NAME}")
            lines.append(f"- Kurum: {item['organisation']}")
            lines.append(f"- Bölüm: {item['department'] or '—'}")
            lines.append(f"- Yayın tarihi: {item['posted'] or '—'}")
            lines.append(f"- Son başvuru tarihi: {item['deadline'] or '—'}")
            lines.append("")
        append_results(lines)
        print(f"{len(new_listings)} yeni ilan bulundu ({SOURCE_NAME})")
    else:
        print(f"Yeni ilan bulunamadı ({SOURCE_NAME}).")

    save_seen(SOURCE_NAME, seen)


if __name__ == "__main__":
    main()
