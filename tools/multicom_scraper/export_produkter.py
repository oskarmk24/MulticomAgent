"""Convert the scraped CSV into the agent's product file (the format backend/kjopsveileder/katalog.py reads).

    multicom_products.csv  ->  data_test.json  (in the repository root)

No network: this only reads the CSV made by scraper.py.
Run from this folder:  python export_produkter.py
The backend uses data_test.json automatically: start it with ./start.sh or start.ps1 from the repository root.
"""
import argparse
import csv
import json
import re
from datetime import date
from pathlib import Path

from build_ai_file import extract_compat
from scraper import CSV_DELIMITER, CSV_ENCODING, OUTPUT_FILE

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_OUTPUT = REPO_ROOT / "data_test.json"

# Part type from build_ai_file -> "kategori" in the agent's Product model.
# "pc" (complete PCs) has no category in the agent yet, so those rows are skipped.
TYPE_TO_KATEGORI = {
    "cpu": "CPU",
    "motherboard": "Hovedkort",
    "ram": "RAM",
    "gpu": "GPU",
    "psu": "PSU",
    "case": "Kabinett",
    "cooler": "Kjøler",
    "ssd": "SSD",
    "hdd": "HDD",
}

# Compact fields copied into "spesifikasjoner" when they have a value
SPEC_FIELDS = [
    "ram_slots", "max_ram_gb", "ram_gb", "ram_modules", "ram_speed_mts",
    "form_factor", "m2_slots", "m2_size", "interface", "drive_size",
    "length_mm", "case_max_gpu_mm", "case_max_cooler_mm", "cooler_height_mm",
    "cpu_power_w", "cpu_max_power_w", "min_psu_w",
]


def agent_socket(socket):
    """The agent writes Intel sockets with a space: 'LGA1700' -> 'LGA 1700', 'AM5, LGA1851' -> 'AM5, LGA 1851'."""
    return re.sub(r"LGA(\d)", r"LGA \1", socket or "")


def as_number(text):
    """'4' -> 4, '319.8' -> 319.8, anything else unchanged."""
    try:
        value = float(text)
    except (TypeError, ValueError):
        return text
    return int(value) if value.is_integer() else value


def product_id(raw):
    """'MC-<sku>'; falls back to the p-number in the URL."""
    sku = (raw.get("sku") or "").strip()
    if not sku:
        found = re.search(r"/p(\d+)$", raw.get("url", ""))
        sku = found.group(1) if found else ""
    return f"MC-{sku}" if sku else ""


def to_product(raw, scraped_on):
    """One raw CSV row -> one product dict in the agent's format, or None with a reason."""
    compact = extract_compat(raw)
    kategori = TYPE_TO_KATEGORI.get(compact["type"])
    if kategori is None:
        return None, f"no agent category for type '{compact['type'] or '(none)'}'"

    pid = product_id(raw)
    try:
        pris = round(float(raw.get("price") or 0))
    except ValueError:
        pris = 0
    if not pid or not raw.get("name") or pris <= 0 or not raw.get("url"):
        return None, "missing id, name, price or url"

    specs = {}
    if compact["socket"]:
        specs["socket_type"] = agent_socket(compact["socket"])
    if compact["memory_type"]:
        specs["minnetype"] = compact["memory_type"]
    if compact["psu_w"]:
        specs["watt"] = int(float(compact["psu_w"]))
    for field in SPEC_FIELDS:
        if compact[field]:
            specs[field] = as_number(compact[field])
    if compact["cooler_kind"]:
        specs["cooler_type"] = "vannkjøling" if compact["cooler_kind"] == "water" else "luftkjøling"
    specs["lagerstatus"] = "På lager" if compact["availability"] == "InStock" else "Ikke på lager"
    specs["har_spesifikasjoner"] = compact["has_specs"] == "yes"
    # Fields the compatibility checks need but Multicom did not have. The agent must not guess these.
    specs["mangler"] = [f.strip() for f in compact["missing"].split(",") if f.strip()]
    specs["data_hentet"] = scraped_on

    return {
        "id": pid,
        "navn": raw["name"],
        "kategori": kategori,
        "pris": pris,
        "spesifikasjoner": specs,
        "url": raw["url"],
    }, None


def export(src=OUTPUT_FILE, dst=DEFAULT_OUTPUT, scraped_on=None):
    """Write the agent's product file. Returns (number written, list of skipped (name, reason))."""
    scraped_on = scraped_on or date.fromtimestamp(Path(src).stat().st_mtime).isoformat()
    with open(src, newline="", encoding=CSV_ENCODING) as f:
        rows = list(csv.DictReader(f, delimiter=CSV_DELIMITER))

    products, skipped, seen = [], [], set()
    for raw in rows:
        product, reason = to_product(raw, scraped_on)
        if product is None:
            skipped.append((raw.get("name", "")[:60], reason))
        elif product["id"] in seen:
            skipped.append((raw.get("name", "")[:60], "duplicate id"))
        else:
            seen.add(product["id"])
            products.append(product)

    Path(dst).write_text(json.dumps(products, indent=2, ensure_ascii=False), encoding="utf-8")
    return len(products), skipped


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export the scraped CSV to the agent's product file.")
    parser.add_argument("--input", default=OUTPUT_FILE, help=f"scraped CSV (default {OUTPUT_FILE})")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="product file (default: data_test.json in repo root)")
    args = parser.parse_args(argv)

    written, skipped = export(args.input, args.output)
    print(f"Wrote {written} products to {args.output}")
    for name, reason in skipped:
        print(f"  skipped: {name} ({reason})")


if __name__ == "__main__":
    main()
