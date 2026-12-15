"""Daily scan of TU Eindhoven's PhD vacancy listing (JS-rendered, needs a headless
browser — see common.fetch_rendered_html)."""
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

# filters=1118 is TU/e's "PhD" field-of-expertise facet.
LIST_URL = "https://jobs.tue.nl/en/working-at-tue/vacancy-overview?filters=1118"
SOURCE_NAME = "tue"


def parse_listings(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    listings = []
    for article in soup.select("article.vacancyGrid-entry"):
        link_el = article.select_one("a.vacancyGrid-entry-link")
        title_el = article.select_one("h2.vacancyGrid-entry-title")
        if not link_el or not title_el:
            continue
        title = title_el.get_text(strip=True)
        link = urllib.parse.urljoin("https://jobs.tue.nl", link_el.get("href", ""))

        info_items = [li.get_text(" ", strip=True) for li in article.select("li.iconListBlock")]
        info_text = " | ".join(info_items)

        listings.append(
            {
                "id": f"tue-{link}",
                "title": title,
                "link": link,
                "organisation": "TU Eindhoven",
                "info": info_text,
            }
        )
    return listings


def is_relevant(listing: dict) -> bool:
    haystack = f" {listing['title']} {listing['info']} ".lower()
    has_sport = contains_any_term(haystack, SPORT_TERMS)
    is_phd = contains_any_term(haystack, PHD_TERMS)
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
            lines.append(f"- Bilgi: {item['info'] or '—'}")
            lines.append("")
        append_results(lines)
        print(f"{len(new_listings)} yeni ilan bulundu ({SOURCE_NAME})")
    else:
        print(f"Yeni ilan bulunamadı ({SOURCE_NAME}).")

    save_seen(SOURCE_NAME, seen)


if __name__ == "__main__":
    main()
