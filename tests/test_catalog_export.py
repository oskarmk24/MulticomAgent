"""The scraper's export (tools/multicom_scraper) must produce products the agent can load."""
import csv
import json
import sys
from pathlib import Path

import pytest

from multicom_agent.db.products import ALLE_KATEGORIER, load_products

SCRAPER_DIR = Path(__file__).resolve().parent.parent / "tools" / "multicom_scraper"


@pytest.fixture
def export_module(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRAPER_DIR))
    for name in ("export_produkter", "build_ai_file", "scraper"):
        sys.modules.pop(name, None)       # import the scraper's own modules, not cached ones
    import export_produkter
    yield export_produkter
    for name in ("export_produkter", "build_ai_file", "scraper"):
        sys.modules.pop(name, None)


def test_export_covers_every_agent_category(export_module):
    assert set(export_module.TYPE_TO_KATEGORI.values()) == set(ALLE_KATEGORIER)


def test_exported_file_loads_as_agent_products(export_module, tmp_path):
    def row(category, name, specs, sku):
        return {"url": f"https://www.multicom.no/x/cat-p/c/p{sku}", "name": name, "price": "999.00",
                "currency": "NOK", "availability": "InStock", "brand": "", "sku": sku,
                "category": category, "specs": json.dumps(specs, ensure_ascii=False)}

    rows = [
        row("Prosessor", "Intel Core i9-14900KF", {"Prosessor": {"Prosessorstøpsel": "LGA 1700"}}, "1"),
        row("Hovedkort", "ASUS ProArt X870E", {"Prosessor": {"Prosessorstøpsel": "Sokkel AM5"}}, "2"),
        row("DDR5 RAM", "Kingston FURY 32GB", {}, "3"),
        row("Skjermkort", "RX 7800 XT", {}, "4"),
        row("Strømforsyning", "MSI 750W", {}, "5"),
        row("Kabinett & strømforsyning", "NZXT H5", {}, "6"),
        row("Prosessorkjøling", "Noctua NH-D15 AM5, LGA 1700", {}, "7"),
        row("Intern SSD", "Samsung 990 PRO", {}, "8"),
        row("Interne harddisker", "Seagate 6TB", {}, "9"),
    ]
    src = tmp_path / "in.csv"
    with open(src, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter=";")
        w.writeheader()
        w.writerows(rows)
    dst = tmp_path / "data_test.json"

    written, skipped = export_module.export(src, dst, scraped_on="2026-11-16")
    products = load_products(dst)

    assert written == 9 and skipped == []
    assert {p.kategori for p in products} == set(ALLE_KATEGORIER)
    by_name = {p.navn: p for p in products}
    assert by_name["Intel Core i9-14900KF"].socket_type == "LGA 1700"
    assert by_name["ASUS ProArt X870E"].socket_type == "AM5"
    assert by_name["MSI 750W"].watt == 750
    assert by_name["NZXT H5"].spesifikasjoner["mangler"] == ["form_factor", "case_max_gpu_mm", "case_max_cooler_mm"]
