import pytest
from pathlib import Path
from multicom_agent.db.products import Product, load_products, get_all_products

def test_load_products_returns_pydantic_models():
    products = load_products()
    assert len(products) >= 20
    assert all(isinstance(p, Product) for p in products)

def test_product_fields():
    products = load_products()
    cpu = next(p for p in products if p.id == "MC-CPU-001")
    assert cpu.navn == "AMD Ryzen 5 7600X Prosessor"
    assert cpu.kategori == "CPU"
    assert cpu.pris == 2790
    assert cpu.socket_type == "AM5"
    assert cpu.url.startswith("https://www.multicom.no")

def test_get_all_products_caching():
    p1 = get_all_products()
    p2 = get_all_products()
    assert p1 is p2
