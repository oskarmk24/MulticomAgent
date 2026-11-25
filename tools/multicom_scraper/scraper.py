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

# Agreed with Multicom by e-mail: about 10 000 products, collected once, without overloading
# the web shop. This counts every product already in the CSV, so no combination of runs and
# flags can go past it. Going higher needs a new agreement with Multicom, not a flag.
MAX_PRODUCTS_TOTAL = 10_000

DELAY_SECONDS = 1.5                   # minimum pause between requests (longer if robots.txt asks)

# If the site says it is busy (429) or failing (5xx), or does not answer, wait and try again.
RETRY_STATUS = {429, 500, 502, 503, 504}
MAX_RETRIES = 3                       # per page, after the first attempt
BACKOFF_SECONDS = 30                  # first wait when the site gives no Retry-After; doubles each retry
MAX_WAIT_SECONDS = 600
MAX_CONSECUTIVE_FAILURES = 5          # products in a row that fail -> stop the run, try again later
HEADERS = { "User-Agent": "UiA Student testing, godkjent for skoleprosjekt" }

# mpn (manufacturer part number) and ean identify the exact product, so sizes Multicom does not
# show can be filled in later from the manufacturer without fetching the page again.
FIELDNAMES = ["url", "name", "price", "currency", "availability", "brand", "sku", "mpn", "ean",
              "category", "breadcrumb", "description", "specs"]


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


def pause():
    """Wait between requests: DELAY_SECONDS, or longer if robots.txt sets a Crawl-delay."""
    crawl_delay = _robots.crawl_delay(HEADERS["User-Agent"]) if _robots is not None else None
    time.sleep(max(DELAY_SECONDS, float(crawl_delay or 0)))


def retry_wait(response, attempt):
    """Seconds to wait before retry number attempt+1: the site's Retry-After if it gives one, else doubling."""
    header = response.headers.get("Retry-After", "").strip() if response is not None else ""
    seconds = int(header) if header.isdigit() else BACKOFF_SECONDS * 2 ** attempt
    return min(seconds, MAX_WAIT_SECONDS)


def fetch_html(url):
    """Download one page and return the raw HTML text. This is the only function that fetches pages.

    When the site is busy or failing it backs off and retries a few times, then raises.
    """
    if not allowed_by_robots(url):
        raise PermissionError(f"robots.txt does not allow {url}")
    for attempt in range(MAX_RETRIES + 1):
        try:
            response = requests.get(url, headers=HEADERS, timeout=20)
        except (requests.ConnectionError, requests.Timeout) as e:
            if attempt == MAX_RETRIES:
                raise
            response, problem = None, type(e).__name__
        else:
            if response.status_code not in RETRY_STATUS or attempt == MAX_RETRIES:
                response.raise_for_status()
                return response.text
            problem = f"HTTP {response.status_code}"
        wait = retry_wait(response, attempt)
        print(f"  {problem} from {url}: waiting {wait} s, retry {attempt + 1}/{MAX_RETRIES}")
        time.sleep(wait)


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
    "DDR4 RAM": "/ddr4-ram/cat-c/c1000304",
    "Vannkjøling": "/vannkjoling/cat-c/c100334",
    # Last: the agent has no category for complete PCs yet, so export_produkter.py skips them.
    "Stasjonær PC": "/stasjonaer-pc/cat-c/c100586",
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
        pause()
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
        pause()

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


def parse_breadcrumb(soup):
    """The page's navigation trail without "Forsiden" and the product itself.

    E.g. "PC-komponenter > Kabinett & strømforsyning > Mid tower": the last part is a finer
    sub-category (case size class, air or water cooler) than the category we scraped it from.
    """
    links = soup.select(".b-pathstring a.b-pathstring__item")
    names = [a.get_text(" ", strip=True) for a in links]
    return " > ".join(n for n in names if n and n != "Forsiden")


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
        "mpn": str(product.get("mpn") or ""),
        "ean": str(product.get("gtin13") or product.get("gtin") or ""),
        "category": category,
        "breadcrumb": parse_breadcrumb(soup),
        "description": product.get("description") or "",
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


def upgrade_csv_columns():
    """Give a CSV from before new columns were added the current header. No network.

    Rows already saved keep their values; the new columns stay empty for them, since a product
    is never fetched twice.
    """
    if not os.path.exists(OUTPUT_FILE):
        return
    with open(OUTPUT_FILE, newline="", encoding=CSV_ENCODING) as f:
        reader = csv.DictReader(f, delimiter=CSV_DELIMITER)
        if reader.fieldnames == FIELDNAMES:
            return
        rows = list(reader)
    with open(OUTPUT_FILE, "w", newline="", encoding=CSV_ENCODING) as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES, delimiter=CSV_DELIMITER, restval="")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Added the new columns to {OUTPUT_FILE} ({len(rows)} saved products kept)")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Scrape multicom.no products to CSV.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--limit", type=int, default=DEFAULT_LIMIT,
                       help=f"max products to scrape this run (default {DEFAULT_LIMIT})")
    group.add_argument("--all", action="store_true",
                       help=f"the one agreed full scrape, up to {MAX_PRODUCTS_TOTAL} products in total "
                       "(needs --multicom-approved)")
    parser.add_argument("--multicom-approved", action="store_true",
                        help="confirm this is the full collection agreed with Multicom (required with --all)")
    args = parser.parse_args(argv)
    if args.all and not args.multicom_approved:
        parser.error(f"--all is the one full collection agreed with Multicom (max {MAX_PRODUCTS_TOTAL} "
                     "products, once). Agree in the group first, then confirm with --multicom-approved.")
    return args


def main(argv=None):
    args = parse_args(argv)

    # Check the agreed maximum before sending a single request.
    done = already_done()
    room = MAX_PRODUCTS_TOTAL - len(done)
    if room <= 0:
        print(f"{len(done)} products already saved: the agreed maximum of {MAX_PRODUCTS_TOTAL} is reached. "
              "Ask Multicom before collecting more.")
        return
    limit = room if args.all else min(args.limit, room)

    # A limited run only reads page 1 of each category (one request per category) instead of every page.
    found = get_product_urls(max_pages=200 if args.all else 1)
    todo = [(u, cat) for u, cat in found if u not in done]  # like .Where(p => !done.Contains(p.Url)).ToList()
    print(f"{len(found)} products found, {len(done)} done, {len(todo)} to go")
    todo = todo[:limit]
    print(f"Scraping {len(todo)} products this run ({len(done)} + {len(todo)} of max {MAX_PRODUCTS_TOTAL})")

    upgrade_csv_columns()
    file_exists = os.path.exists(OUTPUT_FILE)
    with open(OUTPUT_FILE, "a", newline="", encoding=CSV_ENCODING) as f:   # "a" = append
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES, delimiter=CSV_DELIMITER)
        if not file_exists:
            writer.writeheader()

        failures_in_a_row = 0
        for i, (url, category) in enumerate(todo, start=1):  # enumerate gives index + item
            try:
                row = parse_product(url)
                row["category"] = category                   # the Multicom category we found it in
                writer.writerow(row)
                f.flush()                                    # save right away
                failures_in_a_row = 0
                print(f"[{i}/{len(todo)}] ok {url}")
            except Exception as e:
                failures_in_a_row += 1
                print(f"[{i}/{len(todo)}] FAILED {url}: {e}")
                if failures_in_a_row >= MAX_CONSECUTIVE_FAILURES:
                    print(f"Stopping: {failures_in_a_row} products failed in a row, so the site may be "
                          "struggling. Saved products are kept; run again later to continue.")
                    return
            pause()


if __name__ == "__main__":
    main()