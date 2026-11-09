#!/usr/bin/env python3
"""Collect a small number of CPUs and motherboards from Multicom via the public sitemap.

The output (data_test.json by default) is real product data from multicom.no.
It is listed in .gitignore and must be generated locally by each developer:

    python scripts/scrape_sitemap.py --limit 8 --max-sitemap-files 2
    PRODUKTDATA_PATH=data_test.json streamlit run app.py

Keep runs small until Multicom has agreed to larger-scale collection.
"""
import argparse
import json
import logging
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))

from multicom_agent.scraper.sitemap import scrape_via_sitemap

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=5, help="Products per category (default: 5)")
    parser.add_argument("--max-sitemap-files", type=int, default=3, help="Sitemap files to read (default: 3)")
    parser.add_argument("--delay", type=float, default=3.0, help="Seconds between requests (default: 3)")
    parser.add_argument("--output", default=str(ROOT_DIR / "data_test.json"), help="Output file")
    parser.add_argument("--dry-run", action="store_true", help="Print results without saving")
    args = parser.parse_args()

    products = scrape_via_sitemap(
        limit_per_category=args.limit,
        max_sitemap_files=args.max_sitemap_files,
        delay_seconds=args.delay,
    )

    for p in products:
        print(f"- [{p.id}] {p.kategori:9} {p.socket_type:9} {p.pris:>6} kr  {p.navn[:70]}")

    if args.dry_run:
        print("Dry-run: ingenting lagret.")
        return
    out = Path(args.output)
    out.write_text(json.dumps([p.model_dump() for p in products], indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Lagret {len(products)} produkter i {out}")


if __name__ == "__main__":
    main()
