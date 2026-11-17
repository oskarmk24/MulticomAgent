import argparse
import csv
import json
import os
import re
import time
import urllib.robotparser
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://www.multicom.no"
OUTPUT_FILE = "multicom_products.csv"

# Norwegian Excel: ";" as column separator, and a BOM ("utf-8-sig") so æøå show correctly.
CSV_DELIMITER = ";"
CSV_ENCODING = "utf-8-sig"

DEFAULT_LIMIT = 10                    # products per run unless --all is given

DELAY_SECONDS = 1.5
HEADERS = { "User-Agent": "UiA Student testing, godkjent for skoleprosjekt" }

FIELDNAMES = ["url", "name", "price", "currency", "availability", "brand", "sku", "category", "specs"]


_robots = None


def allowed_by_robots(url):
    """Check multicom.no/robots.txt (downloaded once per run) before fetching a page."""
    global _robots
    if _robots is None:
        response = requests.get(f"{BASE_URL}/robots.txt", headers=HEADERS, timeout=20)
        response.raise_for_status()
        _robots = urllib.robotparser.RobotFileParser()
        _robots.parse(response.text.splitlines())
    return _robots.can_fetch(HEADERS["User-Agent"], url)


def fetch_html(url):
    """Download one page and return the raw HTML text. This is the only function that hits the network."""
    if not allowed_by_robots(url):
        raise PermissionError(f"robots.txt does not allow {url}")
    response = requests.get(url, headers=HEADERS, timeout=20)
    response.raise_for_status()
    return response.text


def get_page(url):
    return BeautifulSoup(fetch_html(url), "html.parser")


# Step 3.3: the categories in scope (PC, PC components, storage).
# Key = a readable name, value = the category path on multicom.no (everything after BASE_URL,
# without the /pi_1/ps_100 paging part). Copy these from the site menu in your browser.
#
# Subcategories instead of the broad "PC-komponenter", so every row knows what kind of part it is.
# The order matters twice:
#  - a limited run takes 1 product from each category in this order, so the first 10 cover every part type
#  - if a product is listed in two categories, the FIRST one here wins (e.g. a PSU found under both
#    "Strømforsyning" and "Kabinett & strømforsyning" is saved as Strømforsyning)
CATEGORIES = {
    "Prosessor": "/prosessor/cat-c/c100098",
    "Hovedkort": "/hovedkort/cat-c/c100070",
    "DDR5 RAM": "/ddr5-ram/cat-c/c1005070",
    "Skjermkort": "/skjermkort/cat-c/c100121",
    "Strømforsyning": "/stromforsyning/cat-c/c100156",
    "Kabinett & strømforsyning": "/kabinett-stromforsyning/cat-c/c100099",
    "Prosessorkjøling": "/prosessorkjoling/cat-c/c100871",
    "Intern SSD": "/intern-ssd/cat-c/c1004784",
    "Interne harddisker": "/interne-harddisker/cat-c/c101346",
    "Stasjonær PC": "/stasjonaer-pc/cat-c/c100586",
    "DDR4 RAM": "/ddr4-ram/cat-c/c1000304",
    "Vannkjøling": "/vannkjoling/cat-c/c100334",
}

# Part type per category, used by the compatibility rules (build_ai_file.py).
CATEGORY_TYPE = {
    "Prosessor": "cpu",
    "Hovedkort": "motherboard",
    "DDR5 RAM": "ram",
    "DDR4 RAM": "ram",
    "Skjermkort": "gpu",
    "Strømforsyning": "psu",
    "Kabinett & strømforsyning": "case",   # PSUs here are claimed by "Strømforsyning" first
    "Prosessorkjøling": "cooler",
    "Vannkjøling": "cooler",
    "Intern SSD": "ssd",
    "Interne harddisker": "hdd",
    "Stasjonær PC": "pc",
}


# Product pages on multicom.no look like /<name>/cat-p/c/p<digits>
# (e.g. /gigabyte-motherboard-supports-intel/cat-p/c/p1006897696).
# On category pages the link includes the category number: /<name>/cat-p/c1004750/p5912489.
# We rewrite those to the /c/ form, so a product listed in two categories gets one URL and is scraped once.
# Links like /<name>/system/p<digits> are PC/NAS configurators, not single products, and are skipped.
PRODUCT_LINK = re.compile(r"/cat-p/c\d*/p\d+")
CATEGORY_IN_LINK = re.compile(r"/cat-p/c\d+/p")
PAGE_SIZE = 100


def category_page_url(path, page):
    return f"{BASE_URL}{path}/pi_{page}/ps_{PAGE_SIZE}"


def extract_product_links(html):
    """Return the product URLs on one category page, in page order, without duplicates. No network."""
    soup = BeautifulSoup(html, "html.parser")
    links = []
    seen = set()
    for a in soup.find_all("a", href=True):
        url = urljoin(BASE_URL + "/", a["href"])
        url = url.split("?", 1)[0].split("#", 1)[0]     # drop tracking parameters
        url = CATEGORY_IN_LINK.sub("/cat-p/c/p", url)    # /cat-p/c1004750/p123 -> /cat-p/c/p123
        if PRODUCT_LINK.search(url) and url not in seen:
            seen.add(url)
            links.append(url)
    return links


def list_category(path, max_pages=200):
    """Page through /pi_1/ps_100, /pi_2/ps_100... until a page has no new products."""
    urls = []
    seen = set()
    for page in range(1, max_pages + 1):
        page_links = extract_product_links(fetch_html(category_page_url(path, page)))
        new = [u for u in page_links if u not in seen]
        print(f"  page {page}: {len(page_links)} links, {len(new)} new")
        if not new:                   # empty page, or the site repeated the last page
            break
        seen.update(new)
        urls.extend(new)
        time.sleep(DELAY_SECONDS)
    return urls


def get_product_urls(max_pages=200):
    """Collect (url, category name) pairs from every category, each product once.

    A product listed in several categories belongs to the first of them in CATEGORIES.
    The result alternates between categories (1st from each, then 2nd from each...), so a
    limited test run gets a mix of part types instead of only the first category.
    """
    if not CATEGORIES:
        raise RuntimeError("CATEGORIES is empty: add category paths first (step 3.3)")
    per_category = []
    owner = {}                        # url -> category name
    for name, path in CATEGORIES.items():
        print(f"{name}:")
        category_urls = list_category(path, max_pages=max_pages)
        print(f"{name}: {len(category_urls)} products")
        for u in category_urls:
            owner.setdefault(u, name)     # keeps the first category, ignores later ones
        per_category.append((name, category_urls))
        time.sleep(DELAY_SECONDS)

    result = []
    for i in range(max((len(urls) for _, urls in per_category), default=0)):
        for name, category_urls in per_category:
            if i < len(category_urls) and owner[category_urls[i]] == name:
                result.append((category_urls[i], name))
    return result


def find_json_ld(soup):
    """Collect every object from all <script type="application/ld+json"> blocks into one flat list."""
    items = []
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or tag.get_text())
        except json.JSONDecodeError:
            continue                  # skip a broken block instead of crashing
        if isinstance(data, dict) and "@graph" in data:
            data = data["@graph"]
        items.extend(data if isinstance(data, list) else [data])
    return items


def find_type(items, type_name):
    """Return the first JSON-LD object whose @type is type_name (e.g. "Product"), or None."""
    for item in items:
        if not isinstance(item, dict):
            continue
        t = item.get("@type")
        if t == type_name or (isinstance(t, list) and type_name in t):
            return item
    return None


def parse_specs(soup):
    """Read the "Spesifikasjoner" table (data from Icecat) into {group: {name: value}}.

    These are the fields the AI needs for compatibility, e.g.
    {"Prosessor": {"Prosessorstøpsel": "LGA 1851 (Socket V1)"}, "Minne": {"Støttede minnetyper": "DDR5-SDRAM"}}.
    Returns {} if the product page has no spec table.
    """
    table = soup.select_one("table.table-specification")
    if table is None:
        return {}
    specs = {}
    group = "Generelt"                # used for rows before the first group header
    for row in table.find_all("tr"):
        header = row.find("th")
        if header is not None:
            group = header.get_text(strip=True)
            continue
        cells = row.find_all("td")
        if len(cells) == 2:
            name = cells[0].get_text(" ", strip=True)
            value = cells[1].get_text(" ", strip=True)
            if name:
                specs.setdefault(group, {})[name] = value
    return specs


def parse_product_html(html, url=""):
    """Turn the HTML of one product page into a dict. No network, so this is what the unit tests call."""
    soup = BeautifulSoup(html, "html.parser")
    items = find_json_ld(soup)

    product = find_type(items, "Product")
    if product is None:
        raise ValueError(f"No Product JSON-LD found on {url or 'page'}")

    offers = product.get("offers") or {}
    if isinstance(offers, list):      # some sites give a list of offers
        offers = offers[0] if offers else {}

    brand = product.get("brand") or ""
    if isinstance(brand, dict):
        brand = brand.get("name", "")

    category = ""
    breadcrumbs = find_type(items, "BreadcrumbList")
    if breadcrumbs:
        names = []
        for el in breadcrumbs.get("itemListElement", []):
            item = el.get("item")
            name = el.get("name") or (item.get("name") if isinstance(item, dict) else "")
            if name:
                names.append(name)
        category = " > ".join(names)

    return {
        "url": url,
        "name": product.get("name", ""),
        "price": str(offers.get("price", "")),
        "currency": offers.get("priceCurrency", ""),
        "availability": str(offers.get("availability", "")).rsplit("/", 1)[-1],  # "https://schema.org/InStock" -> "InStock"
        "brand": brand,
        "sku": str(product.get("sku", "")),
        "category": category,
        # Stored as JSON text so one CSV column holds the whole table. json.loads() gives the dict back.
        "specs": json.dumps(parse_specs(soup), ensure_ascii=False),
    }


def parse_product(url):
    """Fetch one product page and parse it."""
    return parse_product_html(fetch_html(url), url)


def already_done():
    """Read URLs already saved, so a crash doesn't mean starting over."""
    if not os.path.exists(OUTPUT_FILE):
        return set()                  # HashSet<string>
    with open(OUTPUT_FILE, newline="", encoding=CSV_ENCODING) as f:
        return {row["url"] for row in csv.DictReader(f, delimiter=CSV_DELIMITER)}   # a "set comprehension", like LINQ .Select().ToHashSet()


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Scrape multicom.no products to CSV.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--limit", type=int, default=DEFAULT_LIMIT,
                       help=f"max products to scrape this run (default {DEFAULT_LIMIT})")
    group.add_argument("--all", action="store_true",
                       help="no limit: the full scrape (needs --multicom-approved)")
    parser.add_argument("--multicom-approved", action="store_true",
                        help="confirm Multicom has agreed to large-scale collection (required with --all)")
    args = parser.parse_args(argv)
    if args.all and not args.multicom_approved:
        parser.error("--all scrapes the whole site. Only run it after Multicom has agreed, "
                     "and confirm with --multicom-approved.")
    return args


def main(argv=None):
    args = parse_args(argv)
    limit = None if args.all else args.limit

    # A limited run only reads page 1 of each category (one request per category) instead of every page.
    found = get_product_urls(max_pages=200 if limit is None else 1)
    done = already_done()
    todo = [(u, cat) for u, cat in found if u not in done]  # like .Where(p => !done.Contains(p.Url)).ToList()
    print(f"{len(found)} products found, {len(done)} done, {len(todo)} to go")
    if limit is not None:
        todo = todo[:limit]
        print(f"Limit: scraping {len(todo)} products this run (use --all for everything)")

    file_exists = os.path.exists(OUTPUT_FILE)
    with open(OUTPUT_FILE, "a", newline="", encoding=CSV_ENCODING) as f:   # "a" = append
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES, delimiter=CSV_DELIMITER)
        if not file_exists:
            writer.writeheader()

        for i, (url, category) in enumerate(todo, start=1):  # enumerate gives index + item
            try:
                row = parse_product(url)
                row["category"] = category                   # the Multicom category we found it in
                writer.writerow(row)
                f.flush()                                    # save right away
                print(f"[{i}/{len(todo)}] ok {url}")
            except Exception as e:
                print(f"[{i}/{len(todo)}] FAILED {url}: {e}")
            time.sleep(DELAY_SECONDS)


if __name__ == "__main__":
    main()