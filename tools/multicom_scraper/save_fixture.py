"""Fetch ONE page and save its HTML for the offline unit tests.

Run:  python save_fixture.py gigabyte    (product page, step 3.2)
      python save_fixture.py category    (Lagring, page 1, step 3.4)

Each run is one request to multicom.no, so note it in the Stage 3 log.
An existing fixture is never fetched again.
"""
import os
import sys

from scraper import category_page_url, fetch_html

FIXTURES = {
    "gigabyte": "https://www.multicom.no/gigabyte-motherboard-supports-intel/cat-p/c/p1006897696",
    # Lagring page 1 (saved already). Lagring is no longer scraped, but it's a good test page.
    "category": category_page_url("/lagring/cat-c/c1004750", 1),
}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in FIXTURES:
        sys.exit(f"Usage: python save_fixture.py [{' | '.join(FIXTURES)}]")

    name = sys.argv[1]
    out = os.path.join("tests", "fixtures", f"{name}.html")
    if os.path.exists(out):
        sys.exit(f"{out} already exists, nothing fetched. Delete it first to fetch again.")

    url = FIXTURES[name]
    print(f"Fetching {url}")
    html = fetch_html(url)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Saved {len(html):,} characters to {out}")
