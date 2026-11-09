"""Small-scale product collection via Multicom's public sitemap.

How it works:
1. Read robots.txt and respect it.
2. Read the sitemap index, then a limited number of sitemap files (cached locally).
3. Pick CPU and motherboard product URLs by words in the address.
4. Fetch a few product pages slowly, identifying honestly, and read the
   schema.org JSON-LD block that the page includes for search engines.

No browser is used: plain HTTP requests are enough because the product data
is embedded in the page HTML.
"""
import json
import logging
import re
import ssl
import time
import urllib.request
import urllib.robotparser
from pathlib import Path
from typing import Any, Iterator, Literal, Optional

import certifi

from multicom_agent.db.products import Product
from multicom_agent.scraper.parser import (
    extract_chipset_from_text,
    extract_memory_type_from_text,
    extract_socket_from_text,
    socket_from_chipset,
)

logger = logging.getLogger(__name__)

BASE_URL = "https://www.multicom.no"
SITEMAP_INDEX_URL = f"{BASE_URL}/sitemap-1-index.xml"
USER_AGENT = "MulticomAgent-PoC/0.1 (student project)"
DEFAULT_CACHE_DIR = Path(__file__).resolve().parent.parent.parent.parent / ".cache" / "sitemaps"
CACHE_MAX_AGE_SECONDS = 24 * 3600

Category = Literal["CPU", "Hovedkort"]

CPU_URL_PATTERN = re.compile(r"^/(amd-ryzen|intel-core)-")
MOTHERBOARD_BRANDS = ("asus", "asrock", "gigabyte", "msi")
# Words that reveal a complete PC, spare part or accessory rather than a retail board
EXCLUDE_WORDS = re.compile(
    r"(nettop|deskslim|barebone|bracket|kabel|cable|laptop|notebook|bundle|kit-|tray-kit|kjoler|cooler)"
)


class PoliteFetcher:
    """HTTP client that identifies itself, respects robots.txt and waits between requests."""

    def __init__(self, delay_seconds: float = 3.0, user_agent: str = USER_AGENT):
        self.delay_seconds = delay_seconds
        self.user_agent = user_agent
        self._last_request = 0.0
        # Verify TLS certificates against certifi's trusted authorities
        # (python.org builds on macOS ship without a system CA list)
        self._ssl_context = ssl.create_default_context(cafile=certifi.where())
        self._robots: Optional[urllib.robotparser.RobotFileParser] = None

    def allowed(self, url: str) -> bool:
        if self._robots is None:
            self._robots = urllib.robotparser.RobotFileParser()
            self._robots.parse(self._download(f"{BASE_URL}/robots.txt").splitlines())
        return self._robots.can_fetch(self.user_agent, url)

    def get(self, url: str, timeout: float = 30.0) -> str:
        if not self.allowed(url):
            raise PermissionError(f"robots.txt tillater ikke {url}")
        return self._download(url, timeout)

    def _download(self, url: str, timeout: float = 30.0) -> str:
        wait = self.delay_seconds - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        request = urllib.request.Request(url, headers={"User-Agent": self.user_agent})
        try:
            with urllib.request.urlopen(request, timeout=timeout, context=self._ssl_context) as response:
                return response.read().decode("utf-8", errors="replace")
        finally:
            self._last_request = time.monotonic()


def _locs(xml_text: str) -> list[str]:
    return re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml_text)


def iter_sitemap_urls(
    fetcher: PoliteFetcher,
    max_files: int = 3,
    cache_dir: Path = DEFAULT_CACHE_DIR,
) -> Iterator[str]:
    """Yield product URLs from the first `max_files` sitemap files (cached for 24 hours)."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    sitemap_files = _locs(fetcher.get(SITEMAP_INDEX_URL))[:max_files]

    for sitemap_url in sitemap_files:
        cached = cache_dir / sitemap_url.rsplit("/", 1)[-1]
        if cached.exists() and time.time() - cached.stat().st_mtime < CACHE_MAX_AGE_SECONDS:
            xml_text = cached.read_text(encoding="utf-8")
            logger.info(f"Bruker mellomlagret {cached.name}")
        else:
            logger.info(f"Laster ned {sitemap_url}")
            xml_text = fetcher.get(sitemap_url)
            cached.write_text(xml_text, encoding="utf-8")
        yield from _locs(xml_text)


def classify_product_url(url: str) -> Optional[Category]:
    """Guess the category of a product URL from the words in its address."""
    path = url.removeprefix(BASE_URL).lower()
    if "/cat-p/" not in path or EXCLUDE_WORDS.search(path):
        return None
    if CPU_URL_PATTERN.search(path):
        return "CPU"
    slug = path.split("/cat-p/")[0]
    if slug.lstrip("/").startswith(MOTHERBOARD_BRANDS) and extract_chipset_from_text(slug):
        return "Hovedkort"
    return None


def product_number(url: str) -> int:
    """Numeric product number at the end of the URL (higher means newer)."""
    found = re.search(r"/p(\d+)$", url)
    return int(found.group(1)) if found else 0


def extract_jsonld_product(html: str) -> Optional[dict[str, Any]]:
    """Return the schema.org Product object embedded in a page, if present."""
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        items = data.get("@graph", [data]) if isinstance(data, dict) else data
        for item in items:
            if isinstance(item, dict) and item.get("@type") == "Product":
                return item
    return None


def product_from_jsonld(item: dict[str, Any], category: Category, url: str) -> Optional[Product]:
    """Convert a schema.org Product into our Product model. Returns None if socket-type is unknown."""
    name = str(item.get("name", "")).strip()
    description = str(item.get("description", ""))
    offers = item.get("offers") or {}
    if isinstance(offers, list):
        offers = offers[0] if offers else {}
    sku = str(item.get("sku", "")).strip()

    try:
        price = round(float(offers.get("price", 0)))
    except (TypeError, ValueError):
        price = 0
    if not name or not sku or price <= 0:
        return None

    text = f"{name} {description}"
    specs: dict[str, Any] = {}

    if category == "CPU":
        socket = extract_socket_from_text(text)
    else:
        chipset = extract_chipset_from_text(name)
        socket = extract_socket_from_text(text) or socket_from_chipset(chipset)
        if chipset:
            specs["brikkesett"] = chipset
    if not socket:
        return None
    specs["socket_type"] = socket

    memory = extract_memory_type_from_text(text)
    if memory:
        specs["minnetype"] = memory
    if item.get("mpn"):
        specs["produsentens_varenr"] = item["mpn"]
    specs["lagerstatus"] = "På lager" if "InStock" in str(offers.get("availability", "")) else "Ikke på lager"

    return Product(
        id=f"MC-{sku}",
        navn=name,
        kategori=category,
        pris=price,
        spesifikasjoner=specs,
        url=str(offers.get("url") or url),
    )


def scrape_via_sitemap(
    limit_per_category: int = 5,
    max_sitemap_files: int = 3,
    delay_seconds: float = 3.0,
    fetcher: Optional[PoliteFetcher] = None,
) -> list[Product]:
    """Collect a small number of CPUs and motherboards via the sitemap."""
    fetcher = fetcher or PoliteFetcher(delay_seconds=delay_seconds)

    candidates: dict[Category, list[str]] = {"CPU": [], "Hovedkort": []}
    for url in iter_sitemap_urls(fetcher, max_files=max_sitemap_files):
        category = classify_product_url(url)
        if category:
            candidates[category].append(url)

    products: list[Product] = []
    for category, urls in candidates.items():
        logger.info(f"Fant {len(urls)} {category}-adresser i sitemap")
        collected = 0
        for url in sorted(set(urls), key=product_number, reverse=True):
            if collected >= limit_per_category:
                break
            try:
                html = fetcher.get(url)
            except Exception as e:
                logger.warning(f"Kunne ikke hente {url}: {e}")
                continue
            item = extract_jsonld_product(html)
            product = product_from_jsonld(item, category, url) if item else None
            if product:
                products.append(product)
                collected += 1
                logger.info(f"Hentet [{product.id}] {product.navn[:60]} | {product.socket_type} | {product.pris} kr")
            else:
                logger.info(f"Hoppet over (mangler data eller sokkel): {url}")
    return products
