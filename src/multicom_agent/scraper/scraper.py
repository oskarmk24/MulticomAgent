import json
import logging
from pathlib import Path
from typing import Any, Literal, Optional

from multicom_agent.db.products import DEFAULT_DATA_PATH, Product, clear_product_cache, load_products
from multicom_agent.scraper.parser import normalize_product_record

logger = logging.getLogger(__name__)

CATEGORY_URLS = {
    "CPU": "https://www.multicom.no/pc-komponenter/prosessor/cat-c/c100164",
    "Hovedkort": "https://www.multicom.no/pc-komponenter/hovedkort/cat-c/c100160",
}

class MulticomScraper:
    def __init__(self, headless: bool = True, timeout: int = 15000):
        self.headless = headless
        self.timeout = timeout

    async def scrape_category(
        self,
        category: Literal["CPU", "Hovedkort"],
        limit: int = 30,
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

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=self.headless)
                page = await browser.new_page()
                page.set_default_timeout(self.timeout)

                logger.info(f"Navigating to {url}...")
                await page.goto(url, wait_until="domcontentloaded")

                # Try common product card selectors
                selectors = [
                    ".product-list-item",
                    ".product-item",
                    "article.product",
                    ".product-card",
                    "div[data-product-id]",
                ]

                product_elements = []
                for sel in selectors:
                    try:
                        await page.wait_for_selector(sel, timeout=3000)
                        product_elements = await page.query_selector_all(sel)
                        if product_elements:
                            logger.info(f"Found {len(product_elements)} products with selector '{sel}'")
                            break
                    except Exception:
                        continue

                # If specific selectors didn't match, extract links containing product patterns
                if not product_elements:
                    logger.info("Extracting product links from anchor tags...")
                    anchors = await page.query_selector_all("a[href*='/cat-p/c/p']")
                    for a in anchors[:limit]:
                        href = await a.get_attribute("href") or ""
                        full_url = href if href.startswith("http") else f"https://www.multicom.no{href}"
                        text = await a.inner_text()
                        
                        # Extract product ID from URL
                        prod_id = href.split("/p")[-1].split("?")[0].split("/")[0] if "/p" in href else ""
                        if prod_id and text:
                            raw_item = {
                                "id": f"MC-{prod_id}",
                                "navn": text.split("\n")[0].strip(),
                                "kategori": category,
                                "pris_raw": text,
                                "spesifikasjoner_raw": text,
                                "url": full_url,
                            }
                            normalized = normalize_product_record(raw_item)
                            if normalized:
                                products.append(normalized)

                await browser.close()

        except Exception as e:
            logger.warning(f"Error during Playwright scrape of {category}: {e}")

        return products[:limit]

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
