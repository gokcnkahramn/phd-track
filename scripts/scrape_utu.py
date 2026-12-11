"""Daily scan of the University of Turku's open-positions listing.

utu.fi fetches vacancies client-side and injects a JSON-LD block of
schema.org JobPosting entries once loaded — rendering with a headless browser
(see common.fetch_rendered_html) and parsing that JSON is far more robust
than scraping CSS, and gives structured fields for free.
"""
import json
import re
import sys

from common import (
    PHD_TERMS,
    SPORT_TERMS,
    contains_any_term,
    fetch_rendered_html,
    load_seen,
    save_seen,
    append_results,
)

LIST_URL = "https://utu.fi/en/university/come-work-with-us/open-vacancies"
SOURCE_NAME = "utu.fi"


def parse_listings(html: str) -> list[dict]:
    listings = []
    for match in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        try:
            data = json.loads(match.group(1))
        except json.JSONDecodeError:
            continue
        graph = data.get("@graph", data if isinstance(data, list) else [data])
        for entry in graph:
            if not isinstance(entry, dict) or entry.get("@type") != "JobPosting":
                continue
            org = entry.get("hiringOrganization", {})
            listings.append(
                {
                    "id": f"utu-{entry.get('url', entry.get('identifier', entry.get('title')))}",
                    "title": entry.get("title", "").strip(),
                    "link": entry.get("url", LIST_URL),
                    "organisation": org.get("name", "University of Turku") if isinstance(org, dict) else "University of Turku",
                    "deadline": entry.get("validThrough", ""),
                    "description": (entry.get("description") or "")[:400],
                }
            )
    return listings


def is_relevant(listing: dict) -> bool:
    haystack = f" {listing['title']} {listing['description']} ".lower()
    has_sport = contains_any_term(haystack, SPORT_TERMS)
    is_phd = contains_any_term(haystack, PHD_TERMS) or "doctoral researcher" in haystack
    return is_phd and has_sport


def main() -> None:
    seen = load_seen(SOURCE_NAME)
    new_listings = []

    try:
        html = fetch_rendered_html(LIST_URL)
        results = parse_listings(html)
    except Exception as exc:  # noqa: BLE001 - playwright raises various error types
        print(f"WARN: fetch failed for {SOURCE_NAME}: {exc}", file=sys.stderr)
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
            lines.append(f"- Son başvuru tarihi: {item['deadline'] or '—'}")
            if item["description"]:
                lines.append(f"- Özet: {item['description']}")
            lines.append("")
        append_results(lines)
        print(f"{len(new_listings)} yeni ilan bulundu ({SOURCE_NAME})")
    else:
        print(f"Yeni ilan bulunamadı ({SOURCE_NAME}).")

    save_seen(SOURCE_NAME, seen)


if __name__ == "__main__":
    main()
