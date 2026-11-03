import json
import pytest
from pathlib import Path
from multicom_agent.db.products import Product
from multicom_agent.scraper.parser import (
    extract_socket_from_text,
    extract_memory_type_from_text,
    extract_wattage_from_text,
    parse_price_string,
    normalize_product_record,
)
from multicom_agent.scraper.scraper import MulticomScraper

def test_extract_socket_from_text():
    assert extract_socket_from_text("AMD Ryzen 5 7600X Prosessor Sokkel AM5") == "AM5"
    assert extract_socket_from_text("Intel Core i7 14700K LGA1700") == "LGA 1700"
    assert extract_socket_from_text("ASUS TUF GAMING B650-PLUS AM5 ATX") == "AM5"
    assert extract_socket_from_text("MSI PRO Z790-P WIFI (LGA 1700)") == "LGA 1700"
    assert extract_socket_from_text("Intel Core Ultra 7 265K LGA1851") == "LGA 1851"
    assert extract_socket_from_text("Uten sokkelinfo") is None

def test_extract_memory_and_wattage():
    assert extract_memory_type_from_text("Corsair Vengeance DDR5 6000MHz 32GB") == "DDR5"
    assert extract_memory_type_from_text("Kingston FURY Beast DDR4 3200MHz") == "DDR4"
    assert extract_memory_type_from_text("Mus og tastatur") is None
    assert extract_wattage_from_text("Corsair RM850e 850W Strømforsyning") == 850
    assert extract_wattage_from_text("Seasonic Focus GX 750 W") == 750
    assert extract_wattage_from_text("GPU uten watt") is None

def test_normalize_product_record_expanded_categories():
    ram_raw = {
        "id": "10001",
        "navn": "Kingston FURY Beast DDR5 6000MHz 32GB",
        "kategori": "RAM",
        "pris_raw": "1 490,-",
        "spesifikasjoner_raw": "2x16GB, CL30",
        "url": "https://www.multicom.no/ram/p10001",
    }
    ram_prod = normalize_product_record(ram_raw)
    assert ram_prod is not None
    assert ram_prod.kategori == "RAM"
    assert ram_prod.minnetype == "DDR5"
    assert ram_prod.pris == 1490

    psu_raw = {
        "id": "10002",
        "navn": "Corsair RM750e 750W PSU",
        "kategori": "PSU",
        "pris_raw": "1 290,-",
        "spesifikasjoner_raw": "ATX 3.0, 80 PLUS Gold",
        "url": "https://www.multicom.no/psu/p10002",
    }
    psu_prod = normalize_product_record(psu_raw)
    assert psu_prod is not None
    assert psu_prod.kategori == "PSU"
    assert psu_prod.watt == 750

    gpu_raw = {
        "id": "10003",
        "navn": "ASUS GeForce RTX 4070 SUPER DUAL EVO",
        "kategori": "GPU",
        "pris_raw": "7 990,-",
        "spesifikasjoner_raw": "12GB GDDR6X",
        "url": "https://www.multicom.no/gpu/p10003",
    }
    gpu_prod = normalize_product_record(gpu_raw)
    assert gpu_prod is not None
    assert gpu_prod.kategori == "GPU"
    assert gpu_prod.pris == 7990

def test_parse_price_string():
    assert parse_price_string("2 790,-") == 2790
    assert parse_price_string("kr 4 990,00") == 4990
    assert parse_price_string("3190") == 3190
    assert parse_price_string("Utsolgt") == 0

def test_normalize_product_record():
    raw = {
        "id": "10642301",
        "navn": "AMD Ryzen 5 7600X Prosessor",
        "kategori": "CPU",
        "pris_raw": "2 790,-",
        "spesifikasjoner_raw": "Sokkel AM5, 6 kjerner, 4.7 GHz",
        "url": "https://www.multicom.no/amd-ryzen-5-7600x-prosessor/cat-p/c/p10642301",
    }
    product = normalize_product_record(raw)
    assert product is not None
    assert product.id == "10642301"
    assert product.pris == 2790
    assert product.socket_type == "AM5"
    assert product.kategori == "CPU"

def test_merge_products_merges_without_duplication(tmp_path: Path):
    test_json = tmp_path / "test_products.json"
    initial_product = Product(
        id="P1",
        navn="Test CPU",
        kategori="CPU",
        pris=1000,
        spesifikasjoner={"socket_type": "AM5"},
        url="https://example.com/p1",
    )
    with open(test_json, "w", encoding="utf-8") as f:
        json.dump([initial_product.model_dump()], f)

    scraper = MulticomScraper()
    new_product = Product(
        id="P2",
        navn="Test Motherboard",
        kategori="Hovedkort",
        pris=1500,
        spesifikasjoner={"socket_type": "AM5"},
        url="https://example.com/p2",
    )

    added = scraper.merge_products([new_product], target_path=test_json)
    assert added == 1

    with open(test_json, "r", encoding="utf-8") as f:
        saved = json.load(f)
    assert len(saved) == 2
    assert {p["id"] for p in saved} == {"P1", "P2"}
