#!/usr/bin/env python3
"""CLI script for scraping Multicom CPU and Motherboard products with Playwright."""
import argparse
import asyncio
import logging
import sys
from pathlib import Path

# Add src to sys.path so script can be invoked from root or scripts dir
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))

from multicom_agent.scraper.scraper import MulticomScraper

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("multicom_scraper")

async def main():
    parser = argparse.ArgumentParser(
        description="Scrape Multicom CPU and Motherboard catalog data into produkter.json"
    )
    parser.add_argument(
        "--category",
        choices=["CPU", "Hovedkort", "all"],
        default="all",
        help="Category to scrape (default: all)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=30,
        help="Max products per category (default: 30)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=str(ROOT_DIR / "produkter.json"),
        help="Output JSON file path",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Scrape and display without saving to file",
    )
    parser.add_argument(
        "--no-headless",
        action="store_true",
        help="Run browser with visible window",
    )

    args = parser.parse_args()

    categories = ["CPU", "Hovedkort"] if args.category == "all" else [args.category]
    scraper = MulticomScraper(headless=not args.no_headless)

    total_scraped = []

    for cat in categories:
        logger.info(f"Starter skraping for kategori: {cat} (maks {args.limit} produkter)...")
        results = await scraper.scrape_category(cat, limit=args.limit)
        logger.info(f"Fant {len(results)} gyldige {cat}-produkter med sokkelinformasjon.")
        total_scraped.extend(results)

    logger.info(f"Totalt hentet ut {len(total_scraped)} produkter.")

    if args.dry_run:
        logger.info("Dry-run aktivert: Ingen endringer skrevet til fil.")
        for p in total_scraped:
            print(f"- [{p.id}] {p.navn} | Sokkel: {p.socket_type} | Pris: {p.pris} kr")
    else:
        out_path = Path(args.output)
        added = scraper.merge_products(total_scraped, target_path=out_path)
        logger.info(f"Flettet data inn i {out_path}. Nye/oppdaterte produkter: {added}.")

if __name__ == "__main__":
    asyncio.run(main())
