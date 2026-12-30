"""Runs every source scraper and prunes old daily reports. Entry point for the
GitHub Actions workflow and for manual local runs."""
import runpy

from common import prune_old_results, write_organisations_report

SCRIPTS = [
    "scrape_euraxess",
    "scrape_jobsacuk",
    "scrape_tue",
    "scrape_academictransfer",
    "scrape_kuleuven",
    "scrape_euromov",
    "scrape_rug",
    "scrape_ugent",
    "scrape_google_alerts",
]


def main() -> None:
    prune_old_results()
    for module in SCRIPTS:
        print(f"--- {module} ---")
        runpy.run_module(module, run_name="__main__")
    write_organisations_report()


if __name__ == "__main__":
    main()
