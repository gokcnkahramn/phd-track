"""Daily scan of academictransfer.com (Dutch academic jobs portal, covers Tilburg
University and others). It's a Nuxt SPA that fetches listings client-side, so
this needs the headless-browser render (see common.fetch_rendered_html).
"""
import sys
import urllib.parse

from bs4 import BeautifulSoup

from common import (
    PHD_TERMS,
    SPORT_TERMS,
    contains_any_term,
    fetch_rendered_html,
    load_seen,
    save_seen,
    append_results,
    record_organisation,
)

SOURCE_NAME = "academictransfer"

KEYWORDS = ["sport", "football", "soccer", "sports analytics"]


def search_url(keyword: str) -> str:
    return f"https://www.academictransfer.com/en/jobs/?keyword={urllib.parse.quote(keyword)}"


def parse_listings(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    listings = []
    for article in soup.select("article"):
        link_el = article.select_one('a[href^="/en/jobs/"]')
        title_el = article.select_one("h3")
        if not link_el or not title_el:
            continue
        title = title_el.get_text(strip=True)
        link = urllib.parse.urljoin("https://www.academictransfer.com", link_el.get("href", ""))

        desc_el = article.select_one("p")
        description = desc_el.get_text(" ", strip=True) if desc_el else ""

        org_el = article.select_one('span[class*="text-right"]')
        organisation = org_el.get_text(strip=True) if org_el else ""

        listings.append(
            {
                "id": f"at-{link}",
                "title": title,
                "link": link,
                "organisation": organisation,
                "description": description,
            }
        )
    return listings


def is_relevant(listing: dict) -> bool:
    haystack = f" {listing['title']} {listing['description']} ".lower()
    has_sport = contains_any_term(haystack, SPORT_TERMS)
    is_phd = contains_any_term(haystack, PHD_TERMS)
    return is_phd and has_sport


def main() -> None:
    seen = load_seen(SOURCE_NAME)
    new_listings = []

    for keyword in KEYWORDS:
        try:
            html = fetch_rendered_html(search_url(keyword))
            results = parse_listings(html)
        except Exception as exc:  # noqa: BLE001 - playwright raises various error types
            print(f"WARN: fetch failed for '{keyword}' ({SOURCE_NAME}): {exc}", file=sys.stderr)
            continue

        for listing in results:
            if not is_relevant(listing):
                continue
            if listing["organisation"]:
                record_organisation(listing["organisation"], "Netherlands", SOURCE_NAME, listing["title"])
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
