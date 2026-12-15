"""Shared constants and helpers for the per-source scraper scripts."""
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "results"
ORGANISATIONS_PATH = DATA_DIR / "organisations.json"
ORGANISATIONS_REPORT_PATH = ROOT / "ORGANISATIONS.md"

RESULTS_RETENTION_DAYS = 7

# Terms indicating the position is a PhD/doctoral one (student or job tied to
# doctoral work), not just any academic post.
PHD_TERMS = [
    "phd",
    "ph.d",
    "doctoral",
    "doctorate",
    "dottorato",
    "doctorand",
]

SPORT_TERMS = [
    "sport",
    "football",
    "soccer",
    "basketball",
    "volleyball",
    "hockey",
    "athlete",
]

ANALYTICS_TERMS = [
    "analytics",
    "data science",
    "machine learning",
    "statistic",
    "artificial intelligence",
    "ai",
    "predictive model",
    "performance analysis",
    "match analysis",
    "tabular",
    "expected goals",
]


# Only these countries are in scope (user's own mobility constraint — everywhere
# else, including the Nordics and Belgium, is excluded even if a listing is a
# strong topical match).
ALLOWED_COUNTRIES = {
    "netherlands",
    "spain",
    "portugal",
    "united kingdom",
    "uk",
    "great britain",
    "england",
    "scotland",
    "wales",
    "northern ireland",
    "france",
    "italy",
    "belgium",
    "ireland",
}


def is_allowed_country(country: str) -> bool:
    """True if `country` names one of the in-scope countries, or is blank (no
    country info to filter on, e.g. a UK-only source that doesn't label it)."""
    if not country:
        return True
    return country.strip().lower() in ALLOWED_COUNTRIES


def contains_any_term(haystack: str, terms: list[str]) -> bool:
    """Word-boundary term match. Plain substring checks would let "sport" match
    inside "transport"/"support"/"passport", so each term is matched as a whole
    word (multi-word terms like "data science" just need the phrase to appear)."""
    for term in terms:
        pattern = r"\b" + re.escape(term.strip()) + r"\b"
        if re.search(pattern, haystack):
            return True
    return False


def seen_path(source_name: str) -> Path:
    safe_name = source_name.replace(".", "_").replace("/", "_")
    return DATA_DIR / f"seen_{safe_name}.json"


def load_seen(source_name: str) -> dict:
    path = seen_path(source_name)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def save_seen(source_name: str, seen: dict) -> None:
    path = seen_path(source_name)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(seen, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def today_results_path() -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    return RESULTS_DIR / f"{date.today().isoformat()}.md"


def append_results(lines: list[str]) -> None:
    """Append markdown lines to today's shared results file, creating the header
    if this is the first source to write to it today."""
    path = today_results_path()
    if not path.exists():
        path.write_text(f"# PhD/research tarama sonuçları — {date.today().isoformat()}\n\n", encoding="utf-8")
    with path.open("a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/123.0 Safari/537.36"
)


def fetch_rendered_html(url: str, wait_ms: int = 2500, timeout_ms: int = 30000) -> str:
    """Render a JS-driven page with a headless browser and return its final HTML.
    Several target sites (AAU, TU/e, Turku, KU Leuven, AcademicTransfer) fetch
    their job listings client-side after load, so a plain `requests.get` only
    sees an empty shell — this is required for those sources."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(user_agent=BROWSER_USER_AGENT)
            page.goto(url, timeout=timeout_ms, wait_until="networkidle")
            page.wait_for_timeout(wait_ms)
            return page.content()
        finally:
            browser.close()


def _normalise_org_name(name: str) -> str:
    return re.sub(r"\s+", " ", name or "").strip()


def record_organisation(name: str, country: str, source: str, example_title: str) -> None:
    """Log an organisation behind a matched listing into data/organisations.json.
    This is the "discovery" mechanism: instead of hand-researching which schools
    are active in sports-analytics PhD recruiting, every real match found by any
    scraper accumulates here over time, building an evidence-based list on its
    own — see ORGANISATIONS.md (written by write_organisations_report)."""
    name = _normalise_org_name(name)
    if not name:
        return

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    data = {}
    if ORGANISATIONS_PATH.exists():
        data = json.loads(ORGANISATIONS_PATH.read_text(encoding="utf-8"))

    now = datetime.now(timezone.utc).isoformat()
    entry = data.get(name, {
        "country": country or "",
        "sources": [],
        "example_titles": [],
        "first_seen": now,
    })
    if source not in entry["sources"]:
        entry["sources"].append(source)
    if country and not entry.get("country"):
        entry["country"] = country
    if example_title and example_title not in entry["example_titles"]:
        entry["example_titles"] = (entry["example_titles"] + [example_title])[-3:]
    entry["last_seen"] = now
    data[name] = entry

    ORGANISATIONS_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def write_organisations_report() -> None:
    """Regenerate ORGANISATIONS.md from data/organisations.json: every
    organisation any scraper has ever matched, grouped by country."""
    if not ORGANISATIONS_PATH.exists():
        return
    data = json.loads(ORGANISATIONS_PATH.read_text(encoding="utf-8"))

    by_country: dict[str, list[tuple[str, dict]]] = {}
    for name, entry in data.items():
        country = entry.get("country") or "Bilinmeyen / belirtilmemiş"
        by_country.setdefault(country, []).append((name, entry))

    lines = [
        "# Keşfedilen kurumlar",
        "",
        "Bu dosya elle araştırılmadı — `scripts/common.record_organisation` ile her",
        "scraper'ın bulduğu gerçek eşleşmelerden otomatik üretiliyor. Bir kurum burada",
        "görünüyorsa, en az bir kaynakta gerçekten spor + PhD eşleşmesi vermiş demektir.",
        "",
    ]
    for country in sorted(by_country):
        lines.append(f"## {country.title()}")
        lines.append("")
        for name, entry in sorted(by_country[country]):
            sources = ", ".join(entry.get("sources", []))
            first_seen = entry.get("first_seen", "")[:10]
            lines.append(f"- **{name}** — kaynak: {sources} (ilk görülme: {first_seen})")
            for title in entry.get("example_titles", []):
                lines.append(f"  - {title}")
        lines.append("")

    ORGANISATIONS_REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


def prune_old_results() -> None:
    if not RESULTS_DIR.exists():
        return
    cutoff = date.today() - timedelta(days=RESULTS_RETENTION_DAYS)
    for path in RESULTS_DIR.glob("*.md"):
        try:
            file_date = date.fromisoformat(path.stem)
        except ValueError:
            continue
        if file_date < cutoff:
            path.unlink()
