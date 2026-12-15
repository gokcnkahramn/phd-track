"""Daily scan of KU Leuven's PhD jobsite listing.

kuleuven.be/personeel/jobsite is a Vue SPA — job cards have no plain <a href>
(navigation happens via a JS click handler), so individual listings can't be
deep-linked from static markup. We link to the filtered PhD overview page
instead and surface title/teaser/deadline, which is enough to flag a match
for manual follow-up.
"""
import sys

from bs4 import BeautifulSoup

from common import (
    SPORT_TERMS,
    contains_any_term,
    fetch_rendered_html,
    load_seen,
    save_seen,
    append_results,
    record_organisation,
)

LIST_URL = "https://www.kuleuven.be/personeel/jobsite/jobs/phd?lang=en"
SOURCE_NAME = "kuleuven"


def parse_listings(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    listings = []
    for card in soup.select("div.card.card-primary"):
        title_el = card.select_one("h6")
        if not title_el:
            continue
        title = title_el.get_text(strip=True)

        teaser_el = card.select_one("p.teaser")
        teaser = teaser_el.get_text(strip=True) if teaser_el else ""

        desc_el = card.select_one("p.description")
        description = desc_el.get_text(" ", strip=True) if desc_el else ""

        deadline_el = card.select_one("div.apply_before")
        deadline = deadline_el.get_text(" ", strip=True) if deadline_el else ""

        listings.append(
            {
                # no stable per-job URL available client-side; title is the
                # best unique key we have for dedup against `seen`.
                "id": f"kuleuven-{title}",
                "title": title,
                "link": LIST_URL,
                "organisation": "KU Leuven",
                "teaser": teaser,
                "description": description,
                "deadline": deadline,
            }
        )
    return listings


def is_relevant(listing: dict) -> bool:
    haystack = f" {listing['title']} {listing['teaser']} {listing['description']} ".lower()
    # page is already filtered to /jobs/phd, so only the sport term needs checking
    return contains_any_term(haystack, SPORT_TERMS)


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
        record_organisation(listing["organisation"], "Belgium", SOURCE_NAME, listing["title"])
        if listing["id"] in seen:
            continue
        seen[listing["id"]] = {"title": listing["title"]}
        new_listings.append(listing)

    if new_listings:
        lines = []
        for item in sorted(new_listings, key=lambda x: x["title"]):
            lines.append(f"## {item['title']}")
            lines.append(f"- Kaynak: {SOURCE_NAME} (genel PhD listesi, tıklamayla açılan ilana doğrudan link yok)")
            lines.append(f"- Liste sayfası: {item['link']}")
            lines.append(f"- Kurum: {item['organisation']}")
            if item["teaser"]:
                lines.append(f"- Özet: {item['teaser']}")
            lines.append(f"- Son başvuru tarihi: {item['deadline'] or '—'}")
            lines.append("")
        append_results(lines)
        print(f"{len(new_listings)} yeni ilan bulundu ({SOURCE_NAME})")
    else:
        print(f"Yeni ilan bulunamadı ({SOURCE_NAME}).")

    save_seen(SOURCE_NAME, seen)


if __name__ == "__main__":
    main()
