# Multicom scraper

Collects real product data from multicom.no **once** and turns it into the agent's
product file (`data_test.json`, same format as `produkter.json`). The agent never calls
the scraper; it only reads the exported file.

```
category pages ──► product pages ──► multicom_products.csv ──► data_test.json ──► agent
   (requests)      (BeautifulSoup:     (raw: full spec        (export_produkter.py:
                    JSON-LD + spec      table per product)     socket, RAM type, size,
                    table)                                     watt, "mangler")
```

## Rules (agreed with Multicom, please keep them)

- Every real run sends requests to multicom.no. **Write each run in the Stage 3 log**:
  date, command, number of requests.
- Start with the default 10 products. Agree in the group before a bigger run or `--all`.
- 1.5 s between requests and an honest User-Agent are built in. Don't change them.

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
   `--limit 50` for more, `--all --multicom-approved` for everything (only after Multicom has agreed; `--all` alone is refused).
3. **Export to the agent's format** (no network):
   ```bash
   python export_produkter.py
   ```
   Writes `data_test.json` in the repository root.
4. **Use it in the agent** (from the repository root):
   ```bash
   cd ../..
   PRODUKTDATA_PATH=data_test.json streamlit run app.py
   ```

## What the export contains

Each product gets `id, navn, kategori, pris, spesifikasjoner, url`. Categories:
`CPU, Hovedkort, RAM, GPU, PSU, Kabinett, Kjøler, SSD, HDD` (complete PCs are skipped).

In `spesifikasjoner`:

| Field | Example | Used for |
|---|---|---|
| `socket_type` | `AM5`, `LGA 1700` (cooler: `AM5, LGA 1700`) | CPU ↔ board ↔ cooler |
| `minnetype` | `DDR5`, CPU: `DDR4, DDR5` | RAM ↔ board |
| `ram_slots`, `ram_modules`, `max_ram_gb` | `4`, `2`, `192` | RAM kit ↔ board |
| `form_factor` | `ATX` | board ↔ case |
| `m2_slots`, `m2_size` | `4`, `2280` | SSD ↔ board |
| `length_mm`, `case_max_gpu_mm` | `319.8`, `400` | GPU ↔ case |
| `cooler_height_mm`, `case_max_cooler_mm` | `168`, `165` | cooler ↔ case |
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
| `tests/` | Offline tests; `fixtures/` holds two saved Multicom pages (private repo only) |
