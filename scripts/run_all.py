"""Runs every source scraper and prunes old daily reports. Entry point for the
GitHub Actions workflow and for manual local runs."""
import runpy

from common import prune_old_results

SCRIPTS = [
    "scrape_euraxess",
    "scrape_jobsacuk",
    "scrape_jyu",
    "scrape_aau",
    "scrape_tue",
    "scrape_utu",
    "scrape_kuleuven",
    "scrape_academictransfer",
]


def main() -> None:
    prune_old_results()
    for module in SCRIPTS:
        print(f"--- {module} ---")
        runpy.run_module(module, run_name="__main__")


if __name__ == "__main__":
    main()
