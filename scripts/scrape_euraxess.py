"""Daily scan of euraxess.ec.europa.eu job listings for sports-analytics-adjacent PhD/research positions.

euraxess's search form is a Drupal view with a POST-only keyword field, but the facet
filter it redirects to (`f[0]=keywords:<value>`) also works as a plain GET parameter,
so no session/token handling is needed.
"""
import re
import sys
import time
import urllib.parse

import requests
from bs4 import BeautifulSoup

from common import (
    PHD_TERMS,
    SPORT_TERMS,
    ANALYTICS_TERMS,
    contains_any_term,
    is_allowed_country,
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

SEARCH_URL = "https://euraxess.ec.europa.eu/jobs/search"
SOURCE_NAME = "euraxess"

# Keyword queries to run. Each is searched independently and results are merged/deduped.
KEYWORDS = [
    "sports analytics",
    "football analytics",
    "soccer analytics",
    "sports data science",
    "sport science data",
    "sports performance analytics",
]

# euraxess tags early-career researcher positions with this profile; it's a useful
# secondary signal when "PhD"/"doctoral" isn't spelled out in the title/description.
PHD_RESEARCHER_PROFILE = "first stage researcher"

# Max result pages fetched per keyword (euraxess paginates 10/page). Kept small and
# throttled below since the site's WAF rate-limits bursts of requests.
MAX_PAGES_PER_KEYWORD = 5
REQUEST_DELAY_SECONDS = 2.0


def fetch_page(keyword: str, page: int, retries: int = 3) -> str:
    q = urllib.parse.quote(keyword)
    url = f"{SEARCH_URL}?f%5B0%5D=keywords%3A{q}"
    if page:
        url += f"&page={page}"
    last_exc = None
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=30)
            if resp.status_code == 403:
                raise requests.RequestException("blocked (403), likely rate-limited")
            resp.raise_for_status()
            return resp.text
        except requests.RequestException as exc:
            last_exc = exc
            time.sleep(REQUEST_DELAY_SECONDS * (attempt + 2))
    raise last_exc


def fetch_results(keyword: str) -> list[dict]:
    all_listings: list[dict] = []
    for page in range(MAX_PAGES_PER_KEYWORD):
        html = fetch_page(keyword, page)
        listings = parse_listings(html)
        if not listings:
            break
        all_listings.extend(listings)
        time.sleep(REQUEST_DELAY_SECONDS)
    return all_listings


def parse_listings(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    listings = []
    for block in soup.select("div#job-teaser-content"):
        article = block.select_one("article.ecl-content-item")
        if not article:
            continue
        title_el = article.select_one("h3.ecl-content-block__title a")
        if not title_el:
            continue
        title = title_el.get_text(strip=True)
        href = title_el.get("href", "")
        job_id_match = re.search(r"/jobs/(\d+)", href)
        if not job_id_match:
            continue
        job_id = job_id_match.group(1)
        link = f"https://euraxess.ec.europa.eu/jobs/{job_id}"

        org_el = article.select_one("li.ecl-content-block__primary-meta-item a")
        org = org_el.get_text(strip=True) if org_el else ""

        posted_el = article.select_one("li.ecl-content-block__primary-meta-item:nth-of-type(2)")
        posted = ""
        if posted_el:
            posted = posted_el.get_text(strip=True).replace("Posted on:", "").strip()

        desc_el = article.select_one("div.ecl-content-block__description p")
        desc = desc_el.get_text(strip=True) if desc_el else ""

        country_el = block.select_one("span.ecl-label--highlight")
        country = country_el.get_text(strip=True) if country_el else ""

        profile_el = article.select_one(".id-Researcher-Profile .ecl-text-standard")
        researcher_profile = profile_el.get_text(" ", strip=True) if profile_el else ""

        listings.append(
            {
                "id": f"euraxess-{job_id}",
                "title": title,
                "link": link,
                "organisation": org,
                "country": country,
                "posted": posted,
                "description": desc,
                "researcher_profile": researcher_profile,
            }
        )
    return listings


def is_relevant(listing: dict) -> bool:
    haystack = f" {listing['title']} {listing['description']} ".lower()
    has_sport = contains_any_term(haystack, SPORT_TERMS)
    has_analytics = contains_any_term(haystack, ANALYTICS_TERMS)
    return has_sport and has_analytics


def fetch_detail(link: str) -> dict:
    """Fetch a job's detail page for fields not present on the search teaser:
    position type (PhD/Master/...), application deadline, start date, and requirements."""
    html = None
    last_exc = None
    for attempt in range(3):
        try:
            resp = requests.get(link, headers=HEADERS, timeout=30)
            if resp.status_code == 403:
                raise requests.RequestException("blocked (403), likely rate-limited")
            resp.raise_for_status()
            html = resp.text
            break
        except requests.RequestException as exc:
            last_exc = exc
            time.sleep(REQUEST_DELAY_SECONDS * (attempt + 2))
    if html is None:
        raise last_exc

    soup = BeautifulSoup(html, "html.parser")
    fields = {}
    for dl in soup.select("dl.ecl-description-list"):
        terms = dl.select("dt.ecl-description-list__term")
        defs = dl.select("dd.ecl-description-list__definition")
        for term, definition in zip(terms, defs):
            fields[term.get_text(strip=True)] = definition.get_text(" ", strip=True)

    skills_label = soup.find("div", string="Skills/Qualifications")
    requirements = ""
    if skills_label:
        skills_block = skills_label.find_next_sibling("div")
        if skills_block:
            requirements = " / ".join(
                li.get_text(" ", strip=True) for li in skills_block.select("li")
            ) or skills_block.get_text(" ", strip=True)

    return {
        "position_type": fields.get("Positions", ""),
        "deadline": fields.get("Application Deadline", ""),
        "start_date": fields.get("Offer Starting Date", ""),
        "requirements": requirements,
    }


def is_phd(listing: dict) -> bool:
    haystack = f" {listing['title']} {listing['description']} ".lower()
    return contains_any_term(haystack, PHD_TERMS) or PHD_RESEARCHER_PROFILE in listing[
        "researcher_profile"
    ].lower()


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
            if not is_allowed_country(listing["country"]):
                continue
            if not (is_relevant(listing) and is_phd(listing)):
                continue
            record_organisation(listing["organisation"], listing["country"], SOURCE_NAME, listing["title"])
            if listing["id"] in seen:
                continue
            seen[listing["id"]] = {"title": listing["title"]}
            new_listings.append(listing)

    # de-dupe within this run (same job can match multiple keywords)
    unique = {item["id"]: item for item in new_listings}
    new_listings = list(unique.values())

    for item in new_listings:
        try:
            item.update(fetch_detail(item["link"]))
        except requests.RequestException as exc:
            print(f"WARN: detail fetch failed for {item['link']}: {exc}", file=sys.stderr)
            item.setdefault("position_type", "")
            item.setdefault("deadline", "")
            item.setdefault("start_date", "")
            item.setdefault("requirements", "")
        time.sleep(REQUEST_DELAY_SECONDS)

    if new_listings:
        lines = []
        for item in sorted(new_listings, key=lambda x: x["title"]):
            lines.append(f"## [{item['title']}]({item['link']})")
            lines.append(f"- Kaynak: {SOURCE_NAME}")
            lines.append(f"- Kurum: {item['organisation'] or '—'}")
            lines.append(f"- Ülke: {item['country'] or '—'}")
            lines.append(f"- Yayın tarihi: {item['posted'] or '—'}")
            lines.append(f"- Pozisyon türü: {item.get('position_type') or '—'}")
            lines.append(f"- Son başvuru tarihi: {item.get('deadline') or '—'}")
            lines.append(f"- Beklenen başlangıç tarihi: {item.get('start_date') or '—'}")
            if item["researcher_profile"]:
                lines.append(f"- Araştırmacı profili: {item['researcher_profile']}")
            if item["description"]:
                lines.append(f"- Özet: {item['description']}")
            if item.get("requirements"):
                lines.append(f"- Gereksinimler: {item['requirements']}")
            lines.append("")
        append_results(lines)
        print(f"{len(new_listings)} yeni ilan bulundu ({SOURCE_NAME})")
    else:
        print(f"Yeni ilan bulunamadı ({SOURCE_NAME}).")

    save_seen(SOURCE_NAME, seen)


if __name__ == "__main__":
    main()
