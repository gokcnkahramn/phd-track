"""Daily scan of Aalborg University's PhD positions listing.

vacancies.aau.dk is a Next.js SPA — job listings are fetched client-side, so a
plain HTTP GET only returns an empty shell. We render it with a headless
browser (see common.fetch_rendered_html) and parse the resulting schema.org
JobPosting microdata, which is clean and doesn't need fragile CSS selectors.
"""
import sys

from bs4 import BeautifulSoup

from common import (
    PHD_TERMS,
    SPORT_TERMS,
    ANALYTICS_TERMS,
    contains_any_term,
    fetch_rendered_html,
    load_seen,
    save_seen,
    append_results,
)

LIST_URL = "https://vacancies.aau.dk/phd-positions"
SOURCE_NAME = "aau"


def parse_listings(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    listings = []
    for card in soup.select('li[itemtype="https://schema.org/JobPosting"]'):
        title_meta = card.select_one('meta[itemprop="title"]')
        if not title_meta:
            continue
        title = title_meta.get("content", "")

        link_el = card.select_one("a[href]")
        link = link_el.get("href", "") if link_el else ""

        dept_meta = card.select_one('meta[itemprop="employmentUnit"]')
        department = dept_meta.get("content", "") if dept_meta else ""

        location_meta = card.select_one('meta[itemprop="jobLocation"]')
        location = location_meta.get("content", "") if location_meta else ""

        deadline_meta = card.select_one('meta[itemprop="validThrough"]')
        deadline = deadline_meta.get("content", "") if deadline_meta else ""

        if not link or not title:
            continue

        listings.append(
            {
                "id": f"aau-{link}",
                "title": title,
                "link": link,
                "organisation": f"Aalborg University — {department}" if department else "Aalborg University",
                "location": location,
                "deadline": deadline,
            }
        )
    return listings


def is_relevant(listing: dict) -> bool:
    haystack = f" {listing['title']} {listing['organisation']} ".lower()
    has_sport = contains_any_term(haystack, SPORT_TERMS)
    is_phd = contains_any_term(haystack, PHD_TERMS)
    # Titles here are short, so require sport+PhD only, same reasoning as jyu.fi.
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
            lines.append(f"- Konum: {item['location'] or '—'}")
            lines.append(f"- Son başvuru tarihi: {item['deadline'] or '—'}")
            lines.append("")
        append_results(lines)
        print(f"{len(new_listings)} yeni ilan bulundu ({SOURCE_NAME})")
    else:
        print(f"Yeni ilan bulunamadı ({SOURCE_NAME}).")

    save_seen(SOURCE_NAME, seen)


if __name__ == "__main__":
    main()
