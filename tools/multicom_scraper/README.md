# Multicom scraper

Collects real product data from multicom.no **once** and turns it into the agent's
product file (`data_test.json`, the format `backend/kjopsveileder/katalog.py` reads). The agent never calls
the scraper; it only reads the exported file.

```
category pages ──► product pages ──► multicom_products.csv ──► data_test.json ──► agent
   (requests)      (BeautifulSoup:     (raw: full spec        (export_produkter.py:
                    JSON-LD + spec      table per product)     socket, RAM type, size,
                    table)                                     watt, "mangler")
```

## What Multicom agreed to (by e-mail)

Multicom said yes to scraping, on these terms:

- **About 10 000 products, collected once.** If we need more, we must ask them first.
- **The web shop must not be overloaded.**
- **Only for this project.** No further distribution or commercial use without an agreement.
- **Only publicly available information.**

What this means for us, and what the code enforces:

| Term | In the code | Up to us |
|---|---|---|
| ~10 000 products | `MAX_PRODUCTS_TOTAL = 10_000` counts every product already in the CSV. No run or flag goes past it. | Don't raise it without a new yes from Multicom. |
| Once | Re-running skips saved products, so a stopped run can resume without fetching anything twice. | No second full scrape later, e.g. to refresh prices. Ask Multicom first. |
| Don't overload | One request at a time, at least 1.5 s apart (longer if `robots.txt` sets a `Crawl-delay`). On 429/5xx or no answer it waits (the site's `Retry-After`, else 30 s, 60 s, 120 s) and retries 3 times. After 5 products fail in a row the run stops. | Don't lower the delay or run several scrapers at once. |
| Project use only | `data_test.json` and the CSV are in `.gitignore`. | Don't share them or put them anywhere public. The two saved pages in `tests/fixtures/` are public Multicom pages kept for the offline tests; the repository was made public for the examiner, so add no more Multicom data to it. |
| Public information | Fetches public pages only, with no login or cookies. | Keep it that way. |

Working rules:

- Every real run sends requests to multicom.no. **Write each run in the Stage 3 log**:
  date, command, number of requests.
- Start with the default 10 products. Agree in the group before the one full run (`--all`).
- The User-Agent is honest and built in. Don't change it.

## Run it (from the repository root)

```bash
source .venv/bin/activate
pip install -r requirements.txt
cd tools/multicom_scraper
```

1. **Offline tests first** (no network, ~1 s):
   ```bash
   pytest
   ```
2. **Scrape** (default: 10 products, 1 from each part type ≈ 22 requests):
   ```bash
   python scraper.py
   ```
   Run it again to add 10 more; products already in the CSV are skipped.
   `--limit 50` for more. The one full collection is `--all --multicom-approved`
   (`--all` alone is refused). It stops at 10 000 products in total and takes several
   hours. If it stops early (network trouble, too many errors), run the same command
   again later to continue.
3. **Export to the agent's format** (no network):
   ```bash
   python export_produkter.py
   ```
   Writes `data_test.json` in the repository root.
4. **Use it in the agent**: the backend picks up `data_test.json` by itself. Start the
   solution from the repository root with `./start.sh` (Mac) or `start.ps1` (Windows).

## What the CSV keeps per product

`url, name, price, currency, availability, brand, sku` (Multicom's number), `mpn` (manufacturer
part number), `ean`, `category` (the category it was scraped from), `breadcrumb` (the page's trail,
e.g. `PC-komponenter > Kabinett & strømforsyning > Mid tower`), `description` (Multicom's short
summary) and `specs` (the full spec table as JSON).

Many cases, GPUs and coolers have no spec table, and their sizes are not anywhere else on the
page either. `mpn` and `ean` identify the exact product, so those sizes can be filled in later
from the manufacturer without fetching Multicom's pages again. Products scraped before these
columns existed (the first 60) have them empty; a run adds the columns to an older CSV by itself.

## What the export contains

Each product gets `id, navn, kategori, pris, spesifikasjoner, url`. Categories:
`CPU, Hovedkort, RAM, GPU, PSU, Kabinett, Kjøler, SSD, HDD` (complete PCs are skipped,
including NUC kits, barebones and mini PCs that Multicom lists under "Kabinett & strømforsyning").

In `spesifikasjoner`:

| Field | Example | Used for |
|---|---|---|
| `socket_type` | `AM5`, `LGA 1700` (cooler: `AM5, LGA 1700`) | CPU ↔ board ↔ cooler |
| `minnetype` | `DDR5`, CPU: `DDR4, DDR5` | RAM ↔ board |
| `ram_slots`, `ram_modules`, `max_ram_gb` | `4`, `2`, `192` | RAM kit ↔ board |
| `form_factor` | `ATX` | board ↔ case |
| `m2_slots`, `m2_size` | `4`, `2280` | SSD ↔ board |
| `length_mm`, `case_max_gpu_mm` | `319.8`, `400` | GPU ↔ case |
| `cooler_height_mm`, `case_max_cooler_mm` | `168`, `165` | air cooler ↔ case |
| `cooler_type` | `luftkjøling` / `vannkjøling` | water coolers get no height check (an AIO's "Høyde" is its radiator) |
| `cpu_power_w`, `min_psu_w`, `watt` | `125`, `750`, `750` | power budget |
| `lagerstatus` | `På lager` | |
| `mangler` | `["case_max_gpu_mm"]` | **fields we could not find** |
| `data_hentet` | `2026-11-16` | prices/stock are a snapshot |

**`mangler` matters:** many cases and coolers on Multicom have no spec table, so their
sizes are unknown. The search tool shows these as `IKKE VERIFISERT (data mangler)`, and
the agent must tell the customer to check that point instead of guessing.

## Files

| File | What it does |
|---|---|
| `scraper.py` | Category pages → product links → product pages → `multicom_products.csv` |
| `build_ai_file.py` | Reads the raw spec table into normalised compatibility fields |
| `export_produkter.py` | CSV → `data_test.json` in the agent's format |
| `save_fixture.py` | Saves one real page for the offline tests (one request) |
| `tests/` | Offline tests; `fixtures/` holds two saved public Multicom pages |
