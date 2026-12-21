"""Daily scan of Ghent University's doctoral-fellow vacancy list (Belgium).

Static HTML, already pre-filtered to PhD-level positions
(ugent.be/en/work/scientific lists "Doctoral fellow" / "Postdoctoral fellow"
rows only). The list table itself has no real project title, just a generic
"Doctoral fellow" label and a department name, so each candidate row's detail
page is fetched to check the actual job description text for sport terms.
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

LIST_URL = "https://www.ugent.be/en/work/scientific"
SOURCE_NAME = "ugent"


def parse_listings(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table", class_="listing")
    if not table:
        return []

    listings = []
    for row in table.find_all("tr")[1:]:
        cells = row.find_all("td")
        if len(cells) < 4:
            continue
        link_el = cells[0].find("a")
        if not link_el:
            continue
        title = link_el.get_text(strip=True)
        if "doctoral" not in title.lower():
            continue  # skip postdoctoral/other rows this table also lists
        link = link_el.get("href", "")
        department = cells[1].get_text(strip=True)
        deadline = cells[3].get_text(strip=True)

        listings.append(
            {
                "id": f"ugent-{link}",
                "title": title,
                "link": link,
                "organisation": "Ghent University",
                "department": department,
                "deadline": deadline,
            }
        )
    return listings


def fetch_detail_text(link: str) -> str:
    r = requests.get(link, headers=HEADERS, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    # scope to #content: the full page's nav/footer mentions "sport facilities"
    # as a generic employee perk, which false-matched SPORT_TERMS on every page.
    content = soup.select_one("#content") or soup
    return content.get_text(" ", strip=True)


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
        if listing["id"] in seen:
            continue  # avoid a detail fetch for rows already reported before
        try:
            detail_text = fetch_detail_text(listing["link"])
        except requests.RequestException as exc:
            print(f"WARN: detail fetch failed for {listing['link']}: {exc}", file=sys.stderr)
            continue

        haystack = f" {listing['department']} {detail_text} ".lower()
        if not contains_any_term(haystack, SPORT_TERMS):
            seen[listing["id"]] = {"title": listing["title"]}
            continue

        record_organisation(listing["organisation"], "Belgium", SOURCE_NAME, listing["department"])
        listing["summary"] = detail_text[:400]
        seen[listing["id"]] = {"title": listing["title"]}
        new_listings.append(listing)

    if new_listings:
        lines = []
        for item in sorted(new_listings, key=lambda x: x["department"]):
            lines.append(f"## [{item['title']} — {item['department']}]({item['link']})")
            lines.append(f"- Kaynak: {SOURCE_NAME}")
            lines.append(f"- Kurum: {item['organisation']}")
            lines.append(f"- Son başvuru tarihi: {item['deadline'] or '—'}")
            lines.append(f"- Özet: {item['summary']}")
            lines.append("")
        append_results(lines)
        print(f"{len(new_listings)} yeni ilan bulundu ({SOURCE_NAME})")
    else:
        print(f"Yeni ilan bulunamadı ({SOURCE_NAME}).")

    save_seen(SOURCE_NAME, seen)


if __name__ == "__main__":
    main()
