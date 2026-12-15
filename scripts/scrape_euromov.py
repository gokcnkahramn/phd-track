"""Daily scan of EuroMov Digital Health in Motion's job-offers page (Université de
Montpellier, France). Static WordPress/Divi page — offers are plain <li> items,
each followed by an anchor whose text is "Link on the offer" / "Lien sur l'offre"
linking to a PDF; there is no stable per-offer id, so the title text is the key.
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

LIST_URL = "https://dhm.euromov.eu/job-offers/"
SOURCE_NAME = "euromov"

OFFER_LINK_TEXTS = {"link on the offer", "lien sur l'offre", "lien sur l’offre"}


def parse_listings(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    listings = []
    for a in soup.find_all("a"):
        text = a.get_text(strip=True).lower()
        if text not in OFFER_LINK_TEXTS:
            continue
        href = a.get("href", "")
        li = a.find_parent("li")
        if not li:
            continue
        title = li.get_text(" ", strip=True)
        for marker in ("Link on the offer", "Lien sur l'offre", "Lien sur l’offre"):
            title = title.replace(marker, "")
        title = title.strip()
        if not title:
            continue
        listings.append(
            {
                "id": f"euromov-{title}",
                "title": title,
                "link": href,
                "organisation": "EuroMov Digital Health in Motion (Université de Montpellier)",
            }
        )
    return listings


def is_relevant(listing: dict) -> bool:
    haystack = f" {listing['title']} ".lower()
    # The page's "PhD POSITIONS" section also contains Master's internship ads
    # (e.g. "AAPMaster2_..." PDFs) with no reliable per-item level marker other
    # than the title text itself, so exclude obvious Master's-level titles.
    if "master" in haystack and "doctorat" not in haystack and "phd" not in haystack:
        return False
    return contains_any_term(haystack, SPORT_TERMS)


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
        record_organisation(listing["organisation"], "France", SOURCE_NAME, listing["title"])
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
            lines.append("")
        append_results(lines)
        print(f"{len(new_listings)} yeni ilan bulundu ({SOURCE_NAME})")
    else:
        print(f"Yeni ilan bulunamadı ({SOURCE_NAME}).")

    save_seen(SOURCE_NAME, seen)


if __name__ == "__main__":
    main()
