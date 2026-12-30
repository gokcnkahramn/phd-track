"""Daily scan of Google Alerts RSS (Atom) feeds.

Unlike the other scripts, this source isn't one institution/board — it's a
standing set of web-wide Google Alerts, each delivered as a public Atom feed
instead of e-mail (set up once at google.com/alerts, "Deliver to" -> "RSS
feed"). Google crawls the whole web for the alert's query, so this is the
"genel/ülke ülke arama" coverage the per-institution scrapers can't give:
it isn't limited to the handful of countries/sites we have a dedicated
scraper for.

Trade-offs versus the other scripts:
- No stable per-listing identity beyond the entry's own Atom <id>, which
  Google assigns — used directly as the "seen" key.
- No structured country/organisation fields, so both are guessed from the
  entry text with simple heuristics (see `guess_country`/`guess_organisation`
  below). Every match should still be read by a human before acting on it.
- Feed entries are not necessarily PhD-specific even though the alert query
  asked for PhD/doctorate terms (Google's matching is loose) — PHD_TERMS and
  SPORT_TERMS are re-checked here as a second filter.
"""
import sys
import xml.etree.ElementTree as ET

import requests
from common import (
    ALLOWED_COUNTRIES,
    PHD_TERMS,
    SPORT_TERMS,
    BROWSER_USER_AGENT,
    contains_any_term,
    load_seen,
    save_seen,
    append_results,
    record_organisation,
)

SOURCE_NAME = "google_alerts"

# One feed per alert created at google.com/alerts with "Deliver to: RSS feed".
FEED_URLS = [
    "https://www.google.com/alerts/feeds/17150494964426964520/4780395317980619879",
    "https://www.google.com/alerts/feeds/17150494964426964520/14412168186917640607",
    "https://www.google.com/alerts/feeds/17150494964426964520/14525335333217216480",
    "https://www.google.com/alerts/feeds/17150494964426964520/14525335333217216583",
]

ATOM_NS = "{http://www.w3.org/2005/Atom}"

# Countries/regions clearly out of ALLOWED_COUNTRIES scope, used to drop
# obviously irrelevant web-wide results (a US/Australian/etc. PhD ad) even
# though they matched the alert's keywords.
DISALLOWED_HINTS = [
    "united states", "usa", "u.s.a", "u.s.", "america",
    "canada", "australia", "new zealand",
    "germany", "deutschland", "switzerland", "austria",
    "sweden", "norway", "denmark", "finland", "iceland",
    "china", "japan", "india", "brazil", "mexico", "south africa",
    "poland", "czech", "hungary", "greece", "turkey", "russia",
]

ALLOWED_HINTS = {
    "netherlands": "Netherlands", "holland": "Netherlands",
    "spain": "Spain", "españa": "Spain",
    "portugal": "Portugal",
    "united kingdom": "United Kingdom", "uk": "United Kingdom",
    "england": "United Kingdom", "scotland": "United Kingdom",
    "wales": "United Kingdom", "northern ireland": "United Kingdom",
    "britain": "United Kingdom",
    "france": "France",
    "italy": "Italy", "italia": "Italy",
    "belgium": "Belgium", "belgique": "Belgium", "belgië": "Belgium",
    "ireland": "Ireland",
}


def guess_country(text: str) -> str | None:
    """Best-effort country guess from free text. Returns one of our allowed
    countries' display name, or None if nothing recognisable was found."""
    lowered = text.lower()
    for hint, display in ALLOWED_HINTS.items():
        if contains_any_term(lowered, [hint]):
            return display
    return None


def mentions_disallowed_country(text: str) -> bool:
    lowered = text.lower()
    return contains_any_term(lowered, DISALLOWED_HINTS)


def guess_organisation(text: str) -> str | None:
    """Best-effort institution-name extraction via common naming patterns
    across the languages likely to appear (English/French/Spanish/Italian/
    Portuguese/Dutch university names). Not reliable enough to skip human
    review, but good enough to seed data/organisations.json."""
    import re

    patterns = [
        r"\bUniversity of [A-Z][\w'’\-]*(?: [A-Z][\w'’\-]*){0,3}",
        r"\b[A-Z][\w'’\-]*(?: [A-Z][\w'’\-]*){0,3} University\b",
        r"\bUniversit[éeà] (?:de |de la |du |degli Studi di |della |di )?[A-Z][\w'’\-]*(?: [A-Z][\w'’\-]*){0,3}",
        r"\bUniversidad(?: de| del| de la)? [A-Z][\w'’\-]*(?: [A-Z][\w'’\-]*){0,3}",
        r"\bUniversidade(?: de| do| da)? [A-Z][\w'’\-]*(?: [A-Z][\w'’\-]*){0,3}",
        r"\bUniversit[àa] degli Studi di [A-Z][\w'’\-]*",
        r"\b[A-Z][\w'’\-]* Metropolitan University\b",
    ]
    for pattern in patterns:
        m = re.search(pattern, text)
        if m:
            return m.group(0).strip()
    return None


def parse_feed(xml_text: str) -> list[dict]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        print(f"WARN: could not parse feed XML: {exc}", file=sys.stderr)
        return []

    feed_title_el = root.find(f"{ATOM_NS}title")
    feed_title = feed_title_el.text if feed_title_el is not None else "google-alerts"

    entries = []
    for entry in root.findall(f"{ATOM_NS}entry"):
        entry_id_el = entry.find(f"{ATOM_NS}id")
        title_el = entry.find(f"{ATOM_NS}title")
        link_el = entry.find(f"{ATOM_NS}link")
        summary_el = entry.find(f"{ATOM_NS}summary") or entry.find(f"{ATOM_NS}content")

        entry_id = entry_id_el.text if entry_id_el is not None else None
        title = (title_el.text or "") if title_el is not None else ""
        link = link_el.get("href") if link_el is not None else ""
        summary = (summary_el.text or "") if summary_el is not None else ""

        if not entry_id:
            continue
        entries.append({
            "id": entry_id,
            "alert_query": feed_title,
            "title": title,
            "link": link,
            "summary": summary,
        })
    return entries


def main() -> None:
    seen = load_seen(SOURCE_NAME)
    new_listings = []

    for feed_url in FEED_URLS:
        try:
            r = requests.get(feed_url, headers={"User-Agent": BROWSER_USER_AGENT}, timeout=20)
            r.raise_for_status()
        except requests.RequestException as exc:
            print(f"WARN: fetch failed for {feed_url}: {exc}", file=sys.stderr)
            continue

        for item in parse_feed(r.text):
            if item["id"] in seen:
                continue
            seen[item["id"]] = {"title": item["title"]}

            haystack = f" {item['title']} {item['summary']} ".lower()
            if not contains_any_term(haystack, PHD_TERMS):
                continue
            if not contains_any_term(haystack, SPORT_TERMS):
                continue
            if mentions_disallowed_country(haystack):
                continue

            country = guess_country(haystack)
            org = guess_organisation(f"{item['title']} {item['summary']}")
            if org:
                record_organisation(org, country or "", SOURCE_NAME, item["title"])

            item["country_guess"] = country or "Belirsiz — elle kontrol edilmeli"
            item["organisation_guess"] = org or "Belirsiz"
            new_listings.append(item)

    if new_listings:
        lines = []
        for item in new_listings:
            lines.append(f"## [{item['title']}]({item['link']})")
            lines.append(f"- Kaynak: {SOURCE_NAME} (alert: {item['alert_query']})")
            lines.append(f"- Tahmini kurum: {item['organisation_guess']}")
            lines.append(f"- Tahmini ülke: {item['country_guess']}")
            if item["summary"]:
                lines.append(f"- Özet: {item['summary'][:400]}")
            lines.append("")
        append_results(lines)
        print(f"{len(new_listings)} yeni ilan bulundu ({SOURCE_NAME})")
    else:
        print(f"Yeni ilan bulunamadı ({SOURCE_NAME}).")

    save_seen(SOURCE_NAME, seen)


if __name__ == "__main__":
    main()
