import asyncio
import json
import logging
from pathlib import Path
from typing import Any, Literal, Optional

from multicom_agent.db.products import DEFAULT_DATA_PATH, Product, clear_product_cache, load_products
from multicom_agent.scraper.parser import normalize_product_record

logger = logging.getLogger(__name__)

CategoryType = Literal["CPU", "Hovedkort", "RAM", "GPU", "PSU"]

CATEGORY_URLS: dict[str, str] = {
    "CPU": "https://www.multicom.no/prosessor/cat-c/c100098",
    "Hovedkort": "https://www.multicom.no/hovedkort/cat-c/c100070",
    "RAM": "https://www.multicom.no/pc-komponenter/minne/cat-c/c100161",
    "GPU": "https://www.multicom.no/pc-komponenter/skjermkort/cat-c/c100162",
    "PSU": "https://www.multicom.no/pc-komponenter/kabinett-og-stromforsyning/cat-c/c100165",
}

class MulticomScraper:
    def __init__(self, headless: bool = True, timeout: int = 20000, politeness_delay: float = 1.5):
        self.headless = headless
        self.timeout = timeout
        self.politeness_delay = politeness_delay

    async def scrape_category(
        self,
        category: CategoryType,
        limit: int = 10,
    ) -> list[Product]:
        """Scrape product items from Multicom for a specific category using Playwright."""
        url = CATEGORY_URLS.get(category)
        if not url:
            raise ValueError(f"Unknown category: {category}")

        try:
            from playwright.async_api import async_playwright
        except ImportError:
            logger.error("Playwright is not installed. Run `pip install playwright && playwright install`.")
            return []

        products: list[Product] = []
        seen_ids: set[str] = set()

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=self.headless)
                context = await browser.new_context(
                    user_agent=(
                        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/124.0.0.0 Safari/537.36"
                    ),
                    viewport={"width": 1280, "height": 800},
                )
                page = await context.new_page()
                page.set_default_timeout(self.timeout)

                logger.info(f"Navigerer til {url}...")
                await page.goto(url, wait_until="domcontentloaded")

                # Politeness delay to ensure gentle request rate and allow dynamic hydration
                if self.politeness_delay > 0:
                    await asyncio.sleep(self.politeness_delay)

                # Product listings are rendered client-side; wait until links appear
                try:
                    await page.wait_for_selector("a[href*='/cat-p/']", timeout=self.timeout)
                except Exception:
                    logger.warning(f"Ingen produktlenker dukket opp for {category} innen tidsfristen.")

                # Find product links matching Multicom catalog URLs
                anchors = await page.query_selector_all("a[href*='/cat-p/']")
                if not anchors:
                    # Fallback to general product detail patterns
                    anchors = await page.query_selector_all("a[href*='/p/']")

                logger.info(f"Fant {len(anchors)} produktlenker på siden for {category}.")

                for a in anchors:
                    if len(products) >= limit:
                        break

                    href = await a.get_attribute("href") or ""
                    full_url = href if href.startswith("http") else f"https://www.multicom.no{href}"
                    text = (await a.inner_text()).strip()

                    # Extract product ID from URL pattern: /cat-p/c100098/p1004925113
                    prod_id = ""
                    if "/p" in href:
                        raw_id = href.split("/p")[-1].split("?")[0].split("/")[0]
                        prod_id = f"MC-{raw_id}"

                    if not prod_id or prod_id in seen_ids or not text:
                        continue

                    # First line is typically product title, remainder contains price/specs
                    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
                    name = lines[0] if lines else ""

                    raw_item = {
                        "id": prod_id,
                        "navn": name,
                        "kategori": category,
                        "pris_raw": text,
                        "spesifikasjoner_raw": text,
                        "url": full_url,
                    }

                    normalized = normalize_product_record(raw_item)
                    if normalized:
                        seen_ids.add(prod_id)
                        products.append(normalized)
                        logger.info(f"Registrert [{normalized.id}] {normalized.navn} ({normalized.pris} kr)")

                await browser.close()

        except Exception as e:
            logger.warning(f"Feil under Playwright-skraping av {category}: {e}")

        return products[:limit]

    def save_products(
        self,
        products: list[Product],
        target_path: Optional[Path] = None,
        fresh: bool = False,
    ) -> int:
        """Save or merge products to the JSON dataset."""
        dest_path = target_path or DEFAULT_DATA_PATH
        if fresh:
            with open(dest_path, "w", encoding="utf-8") as f:
                json.dump([p.model_dump() for p in products], f, indent=2, ensure_ascii=False)
            clear_product_cache()
            return len(products)
        return self.merge_products(products, target_path=dest_path)

    def merge_products(
        self,
        new_products: list[Product],
        target_path: Optional[Path] = None,
    ) -> int:
        """Merge newly scraped products into the JSON dataset, preserving unique items."""
        dest_path = target_path or DEFAULT_DATA_PATH
        existing: list[Product] = []

        if dest_path.exists():
            try:
                existing = load_products(dest_path)
            except Exception as e:
                logger.warning(f"Could not load existing products: {e}")

        existing_by_id = {p.id: p for p in existing}
        added_count = 0

        for p in new_products:
            if p.id not in existing_by_id:
                existing_by_id[p.id] = p
                added_count += 1
            else:
                # Update existing record
                existing_by_id[p.id] = p

        merged = list(existing_by_id.values())

        with open(dest_path, "w", encoding="utf-8") as f:
            json.dump([p.model_dump() for p in merged], f, indent=2, ensure_ascii=False)

        clear_product_cache()
        return added_count
