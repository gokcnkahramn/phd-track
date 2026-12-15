"""Daily scan of the University of Groningen's central vacancy site (werkenbij.rug.nl,
Netherlands). Static WordPress page — each listing is a div.vacature with handy
data-* attributes, including data-ats_d_werkdenkniveauwp_en which is literally
"PhD" for doctoral vacancies, so no PHD_TERMS text-matching is needed.
"""
import sys

import requests
from bs4 import BeautifulSoup

from common import (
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

LIST_URL = "https://werkenbij.rug.nl/en/all-vacancies/"
SOURCE_NAME = "rug"


def parse_listings(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    listings = []
    for block in soup.select("div.vacature"):
        link_el = block.select_one("a.ano-link")
        title_el = block.select_one("h3.entry-title")
        if not link_el or not title_el:
            continue
        title = title_el.get_text(strip=True)
        link = link_el.get("href", "")

        summary_el = block.select_one("div.summary")
        summary = summary_el.get_text(" ", strip=True) if summary_el else ""

        level = block.get("data-ats_d_werkdenkniveauwp_en", "")
        job_type = block.get("data-ats_d_functiesoort_en", "")
        location = block.get("data-ats_d_locatie_en", "")

        listings.append(
            {
                "id": f"rug-{link}",
                "title": title,
                "link": link,
                "organisation": "University of Groningen",
                "summary": summary,
                "level": level,
                "job_type": job_type,
                "location": location,
            }
        )
    return listings


def is_relevant(listing: dict) -> bool:
    is_phd = listing["level"].strip().lower() == "phd"
    haystack = f" {listing['title']} {listing['summary']} ".lower()
    has_sport = contains_any_term(haystack, SPORT_TERMS)
    return is_phd and has_sport


def main() -> None:
    seen = load_seen(SOURCE_NAME)
    new_listings = []

    try:
        r = requests.get(LIST_URL, headers=HEADERS, timeout=20)
        r.raise_for_status()
        results = parse_listings(r.text)
    except requests.RequestException as exc:
        print(f"WARN: fetch failed for {SOURCE_NAME}: {exc}", file=sys.stderr)
        results = []

    for listing in results:
        if not is_relevant(listing):
            continue
        record_organisation(listing["organisation"], "Netherlands", SOURCE_NAME, listing["title"])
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
            lines.append(f"- Pozisyon türü: {item['job_type'] or '—'}")
            lines.append(f"- Konum: {item['location'] or '—'}")
            if item["summary"]:
                lines.append(f"- Özet: {item['summary']}")
            lines.append("")
        append_results(lines)
        print(f"{len(new_listings)} yeni ilan bulundu ({SOURCE_NAME})")
    else:
        print(f"Yeni ilan bulunamadı ({SOURCE_NAME}).")

    save_seen(SOURCE_NAME, seen)


if __name__ == "__main__":
    main()
